"""Nine matched single-case audits after the agent arm closed at 51 attempts."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic
import json
import httpx
from published import context, selected, InstructionProtocol, ProtocolRunner, LLMResponse
from audit import HERE, SYSTEM, URL, hashed, parse_reply, pcl_key, read_cases, record

DEST=HERE/"recovery_wire"
MODEL="Sage-S2.1-Flash"


class Client:
    def __init__(self,name,secret):
        self.name=name
        self.secret=secret

    def complete(self,prompt,system_prompt):
        req={"model":MODEL,"temperature":0,"max_tokens":8192,"messages":[{"role":"system","content":system_prompt},
                                                                        {"role":"user","content":prompt}]}
        with (DEST/(self.name+".sent.json")).open("x",encoding="utf-8") as f:
            json.dump({"time":datetime.now(timezone.utc).isoformat(),"request":req},f,ensure_ascii=False)
        out={}
        t=monotonic()
        try:
            with httpx.Client(timeout=200,trust_env=False,follow_redirects=False) as client:
                r=client.post(URL,headers={"Authorization":"Bearer "+self.secret},json=req)
                out.update(status=r.status_code,raw=r.json())
                r.raise_for_status()
            data=out["raw"]
            return LLMResponse(content=data["choices"][0]["message"].get("content") or "",model=data["model"],
                               tokens_prompt=data["usage"]["prompt_tokens"],tokens_completion=data["usage"]["completion_tokens"])
        except Exception as exc:
            out["error"]=type(exc).__name__
            raise RuntimeError(type(exc).__name__) from None
        finally:
            out["seconds"]=round(monotonic()-t,3)
            (DEST/(self.name+".result.json")).write_text(json.dumps(out,ensure_ascii=False).replace(self.secret,"[redacted]"),encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--allow-real",action="store_true",required=True)
    parser.parse_args()
    ledger=HERE.parent/"agent_runs/runs/ledger"
    assert len(list(ledger.rglob("*.json")))==51
    picked=[(c,r) for c,r in selected() if r["id"] in ("fs/threestudio/requirements_completion","chinook/customer_data_migration")]
    harbor=sorted((r for r in read_cases("exp1_harbor") if r.get("llm_send_allowed",True)),key=lambda r:hashed("IF2/published/"+r["id"]))
    picked.append(("exp1_harbor",harbor[0]))
    tasks=[(c,r,m) for c,r in picked for m in ("single","paired","published")]
    assert len(tasks)==9
    key=pcl_key()
    DEST.mkdir(exist_ok=True)
    def one(job):
        cohort,row,mode=job
        name=hashed("IF2/recovery/"+row["id"])[:12]+"-"+mode
        if (DEST/(name+".sent.json")).exists():
            return
        client=Client(name,key)
        out={"id":row["id"],"method":mode,"cohort":cohort}
        if mode=="published":
            result=ProtocolRunner(client=client).run(InstructionProtocol(),context(cohort,row))
            out.update(error=result.error,findings=[item.to_dict() for item in result.findings])
        else:
            try:
                result=client.complete(json.dumps([record(row,mode)],ensure_ascii=False),SYSTEM)
                out["predictions"]=parse_reply(result.content)
            except Exception as exc:
                out["error"]=type(exc).__name__
        (DEST/(name+".parsed.json")).write_text(json.dumps(out,ensure_ascii=False).replace(key,"[redacted]"),encoding="utf-8")
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(one,sorted(tasks,key=lambda j:hashed("IF2/extras/order/"+j[1]["id"]+j[2]))))
