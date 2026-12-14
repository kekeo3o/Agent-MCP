"""Run the published BenchGuard instruction protocol and parser with a capped PCL transport."""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time

from audit import BASE, HERE, MODEL, URL, compact, hashed, pcl_key, read_cases, record
import httpx

CACHE=BASE/"literature/cache"
sys.path[:0]=[str(CACHE/"benchguard-src/src"),str(CACHE/"benchguard-deps")]
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"]="True"
from benchguard.agent.client import LLMResponse
from benchguard.agent.runner import ProtocolRunner
from benchguard.core.context import VerificationContext
from benchguard.protocols.instruction import InstructionProtocol

UP=BASE.parents[1]/"mcp-universe-lab/upstream"
DEST=HERE/"published_wire"


def source_code(cohort,row):
    name=row["id"]
    if name.startswith("fs/"):
        path=UP/"mcpuniverse/evaluator/mcpmark/filesystem"/name[3:]/"verify.py"
    elif cohort=="calibration":
        path=UP/"mcpuniverse/evaluator/mcpmark/postgres/chinook/customer_data_migration/verify.py"
    elif cohort=="exp1_harbor":
        path=BASE/cohort/"raw/port"/name/"tests/evaluate.py"
    else:
        location=BASE/cohort/"cache/inspect/src/inspect_evals/tau2"
        return compact((location/"retail/scorer.py").read_text("utf-8")+"\n"+(location/"common/scorer.py").read_text("utf-8"),6900)
    raw=path.read_text("utf-8-sig")
    if cohort=="calibration" and not name.startswith("fs/"):
        tree=ast.parse(raw)
        node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="verify_migrated_customers")
        raw=ast.get_source_segment(raw,node)
    return compact(raw,6900)


def selected():
    c=read_cases("calibration")
    names={"fs/threestudio/requirements_completion","chinook/customer_data_migration","fs/desktop/music_report","fs/papers/find_math_paper"}
    selection=[("calibration",row) for row in c if row["id"] in names]
    for cohort in ("exp1_harbor","exp1_inspect"):
        eligible=[row for row in read_cases(cohort) if row.get("llm_send_allowed",True)]
        selection.extend((cohort,row) for row in sorted(eligible,key=lambda r:hashed("IF2/published/"+r["id"]))[:2])
    assert len(selection)==8
    return selection


def context(cohort,row):
    packet=record(row,"single")
    return VerificationContext(task_id=packet["id"],benchmark=cohort,task_instruction=packet["ported_prompt"],
          eval_script_source=source_code(cohort,row),gold_program_source="",
          input_data_description=packet["ported_channels"],expected_output="",
          domain={"exp1_harbor":"spreadsheets","exp1_inspect":"retail support"}.get(cohort,"fixture state change"))


class Transport:
    def __init__(self,name,key):
        self.name=name
        self.key=key

    def complete(self,prompt,system_prompt):
        req={"model":MODEL,"temperature":0,"max_tokens":4096,"messages":[{"role":"system","content":system_prompt},{"role":"user","content":prompt}]}
        with (DEST/(self.name+".sent.json")).open("x",encoding="utf-8") as f:
            json.dump({"time":datetime.now(timezone.utc).isoformat(),"request":req},f,ensure_ascii=False)
        start=time.monotonic()
        trace={}
        try:
            with httpx.Client(trust_env=False,timeout=100,follow_redirects=False) as client:
                response=client.post(URL,headers={"Authorization":"Bearer "+self.key},json=req)
                trace.update(status=response.status_code,raw=response.json())
                response.raise_for_status()
            data=trace["raw"]
            return LLMResponse(content=data["choices"][0]["message"].get("content") or "",model=data["model"],
                               tokens_prompt=data["usage"]["prompt_tokens"],tokens_completion=data["usage"]["completion_tokens"])
        except Exception as exc:
            trace["error"]=type(exc).__name__
            raise RuntimeError(type(exc).__name__) from None
        finally:
            trace["seconds"]=round(time.monotonic()-start,3)
            (DEST/(self.name+".result.json")).write_text(json.dumps(trace,ensure_ascii=False).replace(self.key,"[redacted]"),encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--allow-real",action="store_true")
    args=parser.parse_args()
    entries=[(cohort,row,context(cohort,row)) for cohort,row in selected()]
    print("Prepared official protocol contexts:",len(entries),flush=True)
    if args.allow_real:
        DEST.mkdir(exist_ok=True)
        key=pcl_key()
        def one(entry):
            cohort,row,ctx=entry
            name=cohort+"-"+ctx.task_id
            if (DEST/(name+".sent.json")).exists():
                return
            result=ProtocolRunner(client=Transport(name,key)).run(InstructionProtocol(),ctx)
            summary={"id":row["id"],"cohort":cohort,"error":result.error,"findings":[v.to_dict() for v in result.findings]}
            (DEST/(name+".parsed.json")).write_text(json.dumps(summary,ensure_ascii=False,indent=2).replace(key,"[redacted]"),encoding="utf-8")
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(one,entries))
