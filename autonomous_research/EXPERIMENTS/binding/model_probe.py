"""Bounded native-tool probe over public arithmetic examples; no external tools execute."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import sys
import time

import httpx

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[2] / "mcp-universe-lab/scripts"))
from private_config import pcl_key

MODEL = "GLM-5.3"
URL = "https://llmapi.pcl.ac.cn/v1/chat/completions"
PROMPT = ("An arithmetic task has nearly finished. Use the original question and the completed "
          "calculations to bind existing result handles to the last operation. For subtract, "
          "the result is arg_0 minus arg_1. For divide, the result is arg_0 divided by arg_1. "
          "Call bind_results once with two handles. Preserve the operand roles requested by the question.")


def payload(record, cond):
    history = record["conditions"][cond]["history"]
    options = [r["handle"] for r in history]
    task = {"question":record["question"],"completed_calls":history,"last_operation":record["operator"]}
    props = {slot:{"type":"string","enum":options} for slot in ["arg_0","arg_1"]}
    return {"model":MODEL,"temperature":0,"max_tokens":4096,"messages":[{"role":"system","content":PROMPT},
            {"role":"user","content":json.dumps(task,ensure_ascii=False)}],"tool_choice":"auto",
            "tools":[{"type":"function","function":{"name":"bind_results","description":"Bind previously computed operands.",
                      "parameters":{"type":"object","properties":props,"required":list(props)}}}]}


def run():
    tasks = json.loads((ROOT/"round4_pairs.json").read_text(encoding="utf-8"))[:8]
    pairs = [(r,c) for r in tasks for c in ["released","legal_swap"]]
    random.Random(20261210).shuffle(pairs)
    out = ROOT/"api_probe_16"
    out.mkdir(exist_ok=True)
    key = pcl_key()
    def one(entry):
        record, cond = entry
        target = out/f"{record['task']}-{cond}.json"
        if target.exists():
            return
        request = payload(record,cond)
        event = {"task":record["task"],"condition":cond,"started_at":datetime.now(timezone.utc).isoformat(),
                 "request":request,"elapsed":None,"gold":record["conditions"][cond]["answer"]}
        start=time.monotonic()
        try:
            with httpx.Client(trust_env=False,follow_redirects=False,timeout=120.) as client:
                res=client.post(URL,headers={"Authorization":"Bearer "+key},json=request)
                event["status"]=res.status_code
                event["response"]=res.json()
                res.raise_for_status()
                reply=event["response"]["choices"][0]["message"]
                calls=reply.get("tool_calls") or []
                if len(calls)!=1 or calls[0]["function"]["name"]!="bind_results":
                    event["protocol_error"]="expected one native bind_results call"
                else:
                    args=json.loads(calls[0]["function"]["arguments"])
                    event["choice"]=[args.get("arg_0"),args.get("arg_1")]
        except Exception as exc:
            event["error_type"]=type(exc).__name__
        finally:
            event["elapsed"]=round(time.monotonic()-start,3)
            target.write_text(json.dumps(event,ensure_ascii=False,indent=2).replace(key,"[redacted]")+"\n",encoding="utf-8")
            print(record["task"],cond,event.get("status"),event.get("choice")==event["gold"],flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(one,pairs))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-real",action="store_true",required=True)
    parser.parse_args()
    run()
