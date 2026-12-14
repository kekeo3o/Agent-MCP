"""Six registered higher-budget requests, with no automatic retries."""
import argparse
from datetime import datetime, timezone
import json
from time import monotonic
import httpx
from audit import HERE, MODEL, MODES, URL, SYSTEM, hashed, pcl_key, parse_reply, read_cases, record

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--allow-real",action="store_true",required=True)
    parser.parse_args()
    key=pcl_key()
    path=HERE/"sensitivity_wire"
    path.mkdir(exist_ok=True)
    for cohort in ("calibration","exp1_harbor","exp1_inspect"):
        rows=[r for r in read_cases(cohort) if r.get("llm_send_allowed",True)]
        if cohort=="calibration":
            rows=[r for r in rows if r["id"] in ("fs/threestudio/requirements_completion","chinook/customer_data_migration")]
        rows=sorted(rows,key=lambda r:hashed("IF2/extra/"+r["id"]))[:2]
        assert len(rows)==2
        for mode in MODES:
            stem=cohort+"-"+mode
            marker=path/(stem+".sent.json")
            if marker.exists():
                continue
            request={"model":MODEL,"temperature":0,"max_tokens":12288,"stream":False,"messages":[
                {"role":"system","content":SYSTEM},{"role":"user","content":json.dumps([record(r,mode) for r in rows],ensure_ascii=False)}]}
            with marker.open("x",encoding="utf-8") as f:
                json.dump({"time":datetime.now(timezone.utc).isoformat(),"request":request},f,ensure_ascii=False)
            t=monotonic()
            result={}
            try:
                with httpx.Client(trust_env=False,timeout=160,follow_redirects=False) as client:
                    response=client.post(URL,headers={"Authorization":"Bearer "+key},json=request)
                    result.update(status=response.status_code,raw=response.json())
                    response.raise_for_status()
                result["predictions"]=parse_reply(result["raw"]["choices"][0]["message"]["content"])
            except Exception as exc:
                result["error"]=type(exc).__name__
            result["seconds"]=round(monotonic()-t,3)
            (path/(stem+".result.json")).write_text(json.dumps(result,ensure_ascii=False).replace(key,"[redacted]"),encoding="utf-8")
            print(stem,result.get("status"),result.get("error","ok"),flush=True)
