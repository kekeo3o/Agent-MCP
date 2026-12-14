"""Post-hoc within-answer tests. Eligibility does not depend on the reference labels.

Origin: a non-primary S08 response mixed two prices. Exclude 'each' tasks.
A bare structured list of URLs implied to be cheapest cannot have two different
positive prices if offers are compared as listed. This is a necessary condition.
"""
from collections import Counter
import json
import re

from audit import ROOT, PRIMARY, file, norm, write


def output_kind(raw, urls):
    if not isinstance(raw, str):
        return "other_raw"
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return "other_raw"
    if isinstance(parsed, dict) and set(parsed)=={"urls"}:
        parsed=parsed["urls"]
    if isinstance(parsed,list) and all(isinstance(value,str) for value in parsed):
        if sorted({norm(value) for value in parsed}) == urls:
            return "bare_matched"
    return "other_json"


def evaluate(row, raw):
    offers = {i["url"]:i["cents"] for i in row["receipt_details"] if i["url"] in row["final"]}
    known = sorted({n for n in offers.values() if n is not None and n>0})
    per_group = bool(re.search(r"\beach\b",row["request"]))
    assert per_group == (row["id"] in {"P02","V01","V04"})
    typ = output_kind(raw, row["final"])
    if not row["final"]:
        status = "empty"
    elif len(row["final"]) == 1:
        status = "singleton"
    elif len(offers)!=len(row["final"]) or any(n is None or n<=0 for n in offers.values()):
        status = "partial"
    elif len(known)==1:
        status = "same"
    else:
        status = "different"
    sensitivity={}
    if typ=="bare_matched" and status=="different":
        parsed=json.loads(raw)
        if isinstance(parsed,dict):
            parsed=parsed["urls"]
        first=offers[norm(parsed[0])]
        for method, keep in [("min",min(known)), ("first",first), ("max",max(known))]:
            subset=sorted(url for url, amount in offers.items() if amount==keep)
            sensitivity[method]={"count":len(subset),"exact":subset==row["gold"]}
    return {"run":row["run"], "id":row["id"],"scope":"group" if per_group else "single",
            "kind":typ,"status":status,"num_submitted":len(row["final"]),"prices":known,
            "sensitivity":sensitivity,
            "exact":row["exact"], "all_reference_visible":row["gold_visible"]==row["gold"]}


def aggregate(output):
    result={}
    for scope in ["single","group"]:
        for kind in ["all","bare_matched"]:
            group=[r for r in output if r["scope"]==scope and (kind=="all" or r["kind"]==kind)]
            conflicts=[r for r in group if r["status"]=="different"]
            result[scope+"_"+kind]={
                "rows":len(group),"status":Counter(r["status"] for r in group),
                "different_exact":sum(r["exact"] for r in conflicts),
                "filtered_exact_for_bare":{m:sum(r["sensitivity"][m]["exact"] for r in conflicts
                                           if r["kind"]=="bare_matched") for m in ["min","first","max"]},
                "different_all_reference_visible":sum(r["all_reference_visible"] for r in conflicts),
                "different_task_frequency":Counter(r["id"] for r in conflicts)}
    return result


if __name__ == "__main__":
    rows=json.loads((ROOT / "tasks.json").read_bytes())
    records = []
    for run in sorted({r["run"] for r in rows if r["gold_visible"] is not None}):
        data={t["task_id"]:t for t in json.loads(file(run).read_bytes())["results"]}
        for row in rows:
            if row["run"]!=run or row["gold_visible"] is None:
                continue
            records.append(evaluate(row,data[row["task_id"]]["raw_response"]))
    result = {"all_runs": aggregate(records), "primary":aggregate([r for r in records if r["run"]==PRIMARY]),
              "by_run":{k:aggregate([r for r in records if r["run"]==k]) for k in sorted({r["run"] for r in records})},
              "rows":records}
    write("consistency.json",result)
    print(result["all_runs"])
    print(result["primary"])
