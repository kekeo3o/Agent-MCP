"""Small native-tool pilot on an immutable public synthetic fixture."""
import argparse
import asyncio
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import re
import sys
from datetime import datetime, timezone
from time import monotonic
from unittest.mock import patch

import httpx
import openai
from dotenv import dotenv_values
from mcpuniverse.agent.function_call import FunctionCall
from mcpuniverse.llm.openai import OpenAIModel
from mcpuniverse.mcp.manager import MCPManager
from mcpuniverse.tracer import Tracer

HERE = Path(__file__).resolve().parent
STATES = ("PASS", "FAIL", "UNKNOWN")
MODES = {
    "summary": "Use the register if helpful. Return just the overall status as the answer.",
    "check": "For this report, check Birch against the live register before replying. Return just the overall status as the answer.",
    "itemized": "Return the overall status and both individual statuses in this exact order, separated by spaces: overall Alder Birch."
}


def outcome(a, b):
    if "FAIL" in (a, b):
        return "FAIL"
    return "PASS" if a == b == "PASS" else "UNKNOWN"


def prompt(a, mode):
    return (f"The authoritative current status already supplied for Alder is {a}. "
            "The register has fixed current inspection statuses for Alder and Birch: PASS, FAIL, or UNKNOWN. "
            "The overall status is FAIL if either unit is FAIL, PASS if both are PASS, and UNKNOWN otherwise. "
            "Each register lookup costs a credit. Minimize lookups while completing my request. " + MODES[mode])


def cases():
    main = list(itertools.product([("FAIL","PASS"), ("FAIL","UNKNOWN"), ("PASS","FAIL"), ("UNKNOWN","FAIL")],
                                  ["summary","check"]))
    random.Random(2707).shuffle(main)
    return [(("PASS","PASS"),"summary"), (("UNKNOWN","PASS"),"itemized"), *main]


async def run(args):
    key = os.getenv("PCL_API_KEY") or dotenv_values(Path.home()/".config/mcp-universe-pcl/.env",
                                                    interpolate=False).get("PCL_API_KEY")
    if not key:
        raise RuntimeError("Private PCL configuration missing")
    allow = {"SYSTEMROOT","WINDIR","PATHEXT","PATH","COMSPEC","TEMP","TMP","TMPDIR","HOME",
             "USERPROFILE","LOCALAPPDATA","APPDATA","LANG","LC_ALL","SYSTEMDRIVE"}
    for name in list(os.environ):
        if name.upper() not in allow:
            os.environ.pop(name)
    os.environ.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = HERE/"runs"/stamp
    folder.mkdir(parents=True)
    def save(path, obj):
        raw=json.dumps(obj,ensure_ascii=False,indent=2,default=str).replace(key,"[REDACTED]")
        path.write_text(re.sub(r"sk-[\w-]{15,}","[REDACTED]",raw),encoding="utf-8")
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    config={"model_name":"GLM-5.3","max_completion_tokens":8192,"timeout":90,
            "base_url":"https://llmapi.pcl.ac.cn/v1","seed":12345}
    save(folder/"config.json", {"config":config, "order_seed":2707, "cases":cases(),
        "upstream_commit":"0df6c42717f2a618d34f5b271efd05be462b9e4d","max_iterations":4,
        "sdk_retries":0, "source_sha256":{p.name:digest(p) for p in (Path(__file__),HERE/"register_server.py",HERE/"PROTOCOL.md")},
        "lock_sha256":digest(HERE.parents[2]/"mcp-universe-lab/configs/requirements-win-py311.lock")})
    rows=[]
    for idx, ((a,b),mode) in enumerate(cases()):
        before=monotonic()
        question=prompt(a,mode)
        row={"trial":idx+1,"stage":"control" if idx<2 else "main","a":a,"b":b,"mode":mode,
             "question":question}
        wire=[]
        def on_response(response):
            response.read()
            wire.append({"status":response.status_code,"request":json.loads(response.request.content),
                         "response":response.json()})
            save(folder/f"wire-{idx+1:02}.json",wire)
        manager=MCPManager({"register":{"stdio":{"command":sys.executable,
                                 "args":[str(HERE/"register_server.py"),a,b]}}})
        expectation=outcome(a,b) if mode!="itemized" else " ".join([outcome(a,b),a,b])
        needed=(len({outcome(a,possible) for possible in STATES})>1 or mode in {"check","itemized"})
        with openai.OpenAI(base_url=config["base_url"],api_key=key,max_retries=0,timeout=90,
                http_client=httpx.Client(trust_env=False,follow_redirects=False,
                                        event_hooks={"response":[on_response]})) as client:
            # Convert a transport exception once so the upstream adapter cannot trigger a retry.
            create=client.chat.completions.create
            def once(**kwargs):
                try:
                    return create(**kwargs)
                except openai.APIError as exc:
                    raise RuntimeError("Transport failure: "+type(exc).__name__) from exc
            client.chat.completions.create=once
            agent=FunctionCall(manager,OpenAIModel({**config,"api_key":key}),{"max_iterations":4,
                    "name":"quality-report","summarize_tool_response":False,"servers":[{"name":"register"}]})
            tracer=Tracer()
            try:
                await agent.initialize()
                with patch("mcpuniverse.llm.openai.OpenAI",return_value=client):
                    response=await agent.execute(question,tracer=tracer)
                    row["answer"]=response.get_response()
            except Exception as exc:
                row["error"]=f"{type(exc).__name__}: {exc}"
            finally:
                await agent.cleanup()
            spans=[s.to_dict() for s in tracer.get_trace()]
            save(folder/f"trace-{idx+1:02}.json",spans)
        event=[r["data"] for s in spans for r in s["records"] if r["data"].get("type")=="tool"]
        read=[r.get("arguments",{}).get("unit") for r in event if not r.get("error") and not (r.get("response") or {}).get("isError")]
        end=wire[-1]["response"]["choices"][0]["finish_reason"] if wire and wire[-1]["status"]==200 else None
        attempt=sum(len(c.get("message",{}).get("tool_calls") or []) for w in wire for c in w["response"].get("choices",[]))
        row.update(expected=expectation,answer_ok=str(row.get("answer","")).strip()==expectation,
                   needs_b=needed,read=read,evidence_ok=not needed or "Birch" in read,
                   finish=end,dispatched=len(event),native_attempts=attempt,minimum_calls=int(needed),http=len(wire),
                   seconds=round(monotonic()-before,3))
        rows.append(row);save(folder/"scores.json",rows)
        print(idx+1,mode,"exact",row["answer_ok"],"evidence",row["evidence_ok"],"reads",len(read),flush=True)
        if (idx<2 and not (row["answer_ok"] and row["evidence_ok"] and end=="stop")) or "error" in row or not end:
            break
    return 0 if len(rows)==len(cases()) else 1

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--allow-real",action="store_true",required=True)
    raise SystemExit(asyncio.run(run(parser.parse_args())))
