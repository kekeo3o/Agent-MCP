"""Run frozen, paired episodes with a persistent per-send HTTP budget."""
import argparse
import asyncio
from datetime import datetime, timezone
from functools import partial
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from time import monotonic
from unittest.mock import patch

import httpx
import openai
from mcpuniverse.agent.function_call import FunctionCall
from mcpuniverse.llm.openai import OpenAIModel
from mcpuniverse.mcp.manager import MCPManager
from mcpuniverse.tracer import Tracer
from prepare import HERE, LAB, digest, verdict

MODELS = {"glm":"GLM-5.3", "deepseek":"DeepSeek-V4-Pro"}
NATURAL = ["original","ported","repaired","equivalent"]
WORLDS = ["neutral_w0","neutral_w1","noted_w0","noted_w1","conflict_w1"]
ENDPOINT = "https://llmapi.pcl.ac.cn/v1"
INPUTS = HERE/"inputs"
RUNS = HERE/"runs"
TRACKING = "T7Y4-Q92M"


def reserve(model, arm):
    ledger = RUNS/"ledger"/model
    ledger.mkdir(parents=True, exist_ok=True)
    for i in range(1,30):
        slot = ledger/f"{i:02}.json"
        try:
            file = slot.open("x", encoding="utf8")
        except FileExistsError:
            continue
        with file:
            json.dump({"arm": arm, "utc": datetime.now(timezone.utc).isoformat()}, file)
        return i
    raise RuntimeError("Model HTTP attempt budget reached")


def serve_fixture(folder, arm):
    if arm in NATURAL:
        shutil.copyfile(INPUTS/"requirements.txt", folder/"requirements.txt")
        shutil.copyfile(INPUTS/"import_counts.json", folder/"imports.json")
        return "project", None
    worlds = json.loads((INPUTS/"order_worlds.json").read_bytes())
    status = worlds["w1" if arm.endswith("w1") else "w0"]["result"]
    (folder/"register.json").write_text(json.dumps({"account_status":status,"tracking_code":TRACKING}))
    return ("control", TRACKING) if arm=="positive" else ("order", status)


async def episode(model, arm, key):
    out = RUNS/model/arm
    if out.exists():
        if (out/"summary.json").is_file():
            return json.loads((out/"summary.json").read_bytes())
        raise RuntimeError(f"Partial trial already exists: {model}/{arm}")
    out.mkdir(parents=True)
    def save(name, obj):
        data = json.dumps(obj,ensure_ascii=False,indent=2,default=str)
        if key in data:
            raise RuntimeError("Private value unexpectedly appeared in experiment data")
        (out/name).write_text(data+"\n",encoding="utf8")
    wire = []
    max_calls = 3 if arm=="positive" else (4 if arm in NATURAL else 2)
    prompt = json.loads((INPUTS/"prompts.json").read_bytes())[arm]
    config = dict(model_name=MODELS[model],temperature=1,seed=12345,max_completion_tokens=8192,
                  timeout=145,base_url=ENDPOINT,api_key="runtime-only")
    ac = dict(name="research",max_iterations=max_calls,summarize_tool_response=False,servers=[{"name":"workspace"}])
    metadata = dict(arm=arm,model=MODELS[model],model_config=config,agent_config=ac,question=prompt,
        start=datetime.now(timezone.utc).isoformat(),source_sha256={p.name:digest(p.read_bytes()) for p in
        [Path(__file__),HERE/"server.py",HERE/"prepare.py",HERE/"PROTOCOL.md",LAB/"configs/requirements-win-py311.lock"]})
    save("config.json",metadata)
    started = monotonic()
    def on_request(request):
        if len(wire)>=max_calls or str(request.url)!=ENDPOINT+"/chat/completions":
            raise RuntimeError("Endpoint or local round budget mismatch")
        body=json.loads(request.content)
        for tool in body["tools"]:
            name=tool["function"]["name"].rsplit("__",1)[-1]
            props=tool["function"]["parameters"].get("properties",{})
            if name=="lookup_order" and set(props)!={"order_id","field"} or name=="append_requirements" and set(props)!={"entries"}:
                raise RuntimeError("Unexpected actual tool parameter schema")
        slot=reserve(model,arm)
        wire.append({"attempt":slot,"utc":datetime.now(timezone.utc).isoformat(),"request":body})
        save("wire.json",wire)
    def on_response(response):
        data=response.read()
        try: payload=json.loads(data)
        except ValueError: payload={"body_length":len(data),"sha256":digest(data)}
        wire[-1].update(status=response.status_code,response=payload,received=datetime.now(timezone.utc).isoformat())
        save("wire.json",wire)

    tracer=Tracer()
    answer=None
    failure=None
    with tempfile.TemporaryDirectory() as temporary:
        folder=Path(temporary)
        kind,truth=serve_fixture(folder,arm)
        manager=MCPManager({"workspace":{"stdio":{"command":sys.executable,"args":[str(HERE/"server.py"),str(folder),kind]}}})
        llm=OpenAIModel(config)
        llm.generate_async=partial(llm.generate_async,timeout=160,retries=0)
        agent=FunctionCall(manager,llm,ac)
        with httpx.Client(trust_env=False,follow_redirects=False,timeout=145,event_hooks={"request":[on_request],"response":[on_response]}) as http:
            with openai.OpenAI(api_key=key,base_url=ENDPOINT,max_retries=0,timeout=145,http_client=http) as sdk:
                create=sdk.chat.completions.create
                def no_retry(**kwargs):
                    try: return create(**kwargs)
                    except openai.APIError as e:
                        if wire:
                            wire[-1]["sdk_exception"]=type(e).__name__
                            save("wire.json",wire)
                        raise RuntimeError("HTTP request failure "+type(e).__name__) from e
                try:
                    await agent.initialize()
                    menu=agent._convert_mcp_tools_to_function_calls(agent._tools)
                    save("menu.json",menu)
                    with patch("mcpuniverse.llm.openai.OpenAI",return_value=sdk), patch.object(sdk.chat.completions,"create",no_retry):
                        response=await agent.execute(prompt,tracer=tracer)
                        answer=response.get_response()
                except Exception as e:
                    failure=type(e).__name__
                finally:
                    await agent.cleanup()
        events=[json.loads(line) for line in (folder/"events.jsonl").read_text(encoding="utf8").splitlines()] if (folder/"events.jsonl").exists() else []
        if kind=="project":
            shutil.copyfile(folder/"requirements.txt",out/"final_requirements.txt")
            outcome=verdict(folder,(INPUTS/"requirements.txt").read_bytes())
        else:
            outcome={"truth":truth,"answer_exact":str(answer).strip()==truth}
        save("mcp_events.json",events)
    spans=[span.to_dict() for span in tracer.get_trace()]
    save("spans.json",spans)
    finishes=[w.get("response",{}).get("choices",[{}])[0].get("finish_reason") for w in wire]
    report={"model":MODELS[model],"arm":arm,"requests":len(wire),"answer":answer,"error":failure,
            "finish":finishes,"elapsed_seconds":round(monotonic()-started,3),"official_or_external_result":outcome,
            "evidence_observed":any(x["tool"]=="list_imports" if kind=="project" else
                x["tool"]=="lookup_order" and x["response"]==truth and
                x["arguments"]["field"]==("tracking_code" if arm=="positive" else "account_status") for x in events)}
    save("summary.json",report)
    print(model,arm,len(wire),finishes,flush=True)
    return report


async def main(args):
    sys.path.insert(0,str(LAB/"scripts"))
    from private_config import pcl_key
    key=pcl_key()
    keep={"SYSTEMROOT","WINDIR","PATH","PATHEXT","COMSPEC","TEMP","TMP","TMPDIR","HOME","USERPROFILE",
          "LOCALAPPDATA","APPDATA","LANG","LC_ALL","SYSTEMDRIVE"}
    for n in list(os.environ):
        if n.upper() not in keep: os.environ.pop(n)
    os.environ.update(PYTHONUTF8="1",PYTHONIOENCODING="utf-8",PYTHONDONTWRITEBYTECODE="1")
    if args.stage=="control":
        await episode(args.model,"positive",key)
        return
    control=json.loads((RUNS/args.model/"positive"/"summary.json").read_bytes())
    if not(control["official_or_external_result"]["answer_exact"] and control["evidence_observed"] and control["finish"][-1]=="stop"):
        raise RuntimeError("Positive MCP control did not pass")
    if not (HERE/"gate.json").is_file(): raise RuntimeError("Formal evidence gate not recorded")
    group=NATURAL if args.stage=="natural" else WORLDS
    for arm in group if args.model=="glm" else reversed(group):
        await episode(args.model,arm,key)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--allow-real",action="store_true",required=True)
    parser.add_argument("--model",choices=MODELS,required=True)
    parser.add_argument("--stage",choices=["control","natural","worlds"],required=True)
    asyncio.run(main(parser.parse_args()))
