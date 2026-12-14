"""Post-hoc paired strata for GPT-5-family archives. Do not execute response repr."""
from hashlib import sha256
from collections import Counter
import json
from statistics import median
import re

from audit import ROOT, file, mcp_observations, write

PAIRS = [("mcp","gpt-5"), ("nlweb","gpt-5"), ("nlweb","gpt-5-mini")]


def digest(value):
    return sha256(json.dumps(value,ensure_ascii=False,sort_keys=True).encode("utf-8")).hexdigest()


def features(summary,record):
    content = record["response"]
    assert isinstance(content, str)
    model = set(re.findall(r"'model_name': '([\w.\-]+)'",content))
    effort = list(map(int, re.findall(r"'output_token_details': \{'audio': 0, 'reasoning': (\d+)\}",content)))
    assert len(model)==1 and effort
    prompts=[]
    for role in ["System","Human"]:
        start=role+"Message(content="
        assert content.count(start)==1
        part=content.split(start,1)[1]
        assert ", additional_kwargs=" in part
        prompts.append(digest(part.split(", additional_kwargs=",1)[0]))
    calls=record['tool_calls']
    raw=[(c["tool_name"],c["tool_arguments"],c["tool_output_raw"]) for c in calls]
    seen=list(mcp_observations(record,summary["run"].split("/")[1]))
    offers=sorted(set((x["url"],x["cents"]) for x in seen))
    facts=sorted(set((x["url"],x["cents"],x["title"],x["description"]) for x in seen))
    return {"run":summary["run"],"model":next(iter(model)),"prompt":prompts,
            "reasoning_tokens":effort,"last_reasoning":effort[-1],"calls":len(calls),
            "raw":digest(raw),"facts":digest(facts),"prices":digest(offers),"n":len(offers),
            "scope":summary["scope"],"kind":summary["kind"],"status":summary["status"],
            "exact":summary["exact"],"all_reference_visible":summary["all_reference_visible"],
            "min_filtered_exact":summary["sensitivity"].get("min",{}).get("exact",summary["exact"])}


def check(label,short,medium):
    assert short["scope"]==medium["scope"]=="single"
    return {"id":label,"same_model":short["model"]==medium["model"],"same_prompt":short["prompt"]==medium["prompt"],
            "same_raw":short["raw"]==medium["raw"],"same_facts":short["facts"]==medium["facts"],
            "same_prices":short["prices"]==medium["prices"],
            "both_json":short["kind"]==medium["kind"]=="bare_matched",
            "both_retrieved":short["all_reference_visible"] and medium["all_reference_visible"],
            "default_label":short,"medium_label":medium}


def aggregate(group):
    def stats(key):
        v=[r[key] for r in group]
        return {"different":sum(r["status"]=="different" for r in v),
                "exact":sum(r["exact"] for r in v),
                "min_filtered_exact":sum(r["min_filtered_exact"] for r in v),
                "median_last_reasoning":median(r["last_reasoning"] for r in v) if v else None,
                "nonzero_last_reasoning":sum(r["last_reasoning"]>0 for r in v)}
    return {"n":len(group),"default_label":stats("default_label"),"medium_label":stats("medium_label"),
            "changes_exact":Counter(str(int(r['default_label']['exact']))+"->"+str(int(r['medium_label']['exact'])) for r in group)}


if __name__=="__main__":
    records=json.loads((ROOT / "consistency.json").read_bytes())["rows"]
    by_pair={}
    for role, model in PAIRS:
        pair=role+"/"+model
        conditions=[]
        for key in [pair,pair+"-medium"]:
            rows=[r for r in records if "/".join(r["run"].split("/")[1:3])==key and r["scope"]=="single"]
            assert len(rows)==23
            data=json.loads(file(rows[0]["run"]).read_bytes())["results"]
            from audit import reference
            ref=reference()
            cases={ref[r["task_id"]]["id"]:r for r in data if r["task_id"] in ref}
            conditions.append({r["id"]:features(r,cases[r["id"]]) for r in rows})
        a,b=conditions
        assert a.keys()==b.keys()
        by_pair[pair]=[check(key,a[key],b[key]) for key in sorted(a)]
    pairs=sum(by_pair.values(),[])
    stats={"by_pair":{k:aggregate(v) for k,v in by_pair.items()},"all":aggregate(pairs)}
    for key in ["same_model","same_prompt","same_prices","same_facts","same_raw","both_retrieved","both_json"]:
        stats[key]=aggregate([p for p in pairs if p[key]])
        stats[key+"_strict"]=aggregate([p for p in pairs if p[key] and p["same_model"] and p["same_prompt"] and p["both_json"]])
    write("paired.json",{"summary":stats,"pairs":by_pair})
    for k,v in stats.items():
        if k!="by_pair" and ("strict" in k or k=="all"):
            print(k,v)
