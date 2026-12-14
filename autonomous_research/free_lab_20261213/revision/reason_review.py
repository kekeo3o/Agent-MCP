"""One-reader, post hoc coding of the judge's justifications, not labels on original conversations."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from urllib.request import urlopen

from confirm_cross_tab import ROOT,SOURCE


# Ordinal after filtering unconfirmed calls on passing trajectories (starts at 1).
# A = other/general/earlier agreement, B = direct request, D = changed/conditional/declined.
# C = all other, including missing dialogue/unclear.
TAGGED = {"A":[1,5,6,21,26,28,61,64,68,72,73,88,100,104,123,133,152,153,156,157,158,159],"B":[4,10,11,12,35,40,41,42,43,45,46,52,54,56,57,59,62,65,66,78,79,80,82,83,84,86,87,95,96,105,106,108,109,110,111,112,120,125,126,136,137,141,142,143,144,145,146,148,149,150],"D":[2,7,23,51,53,55,107,117,118,128,129,155]}
INDEX = {idx:code for code,indices in TAGGED.items() for idx in indices}
assert len(INDEX)==sum(map(len,TAGGED.values())) and all(1<=x<=159 for x in INDEX)


def summarize():
    with urlopen(SOURCE,timeout=25) as response:
        src=response.read()
    frozen = json.loads((ROOT/"confirm_cross_tab.json").read_bytes())
    assert frozen["sha256"]==sha256(src).hexdigest()
    records,groups = [],defaultdict(list)
    for line,row in enumerate(src.splitlines(),1):
        report=json.loads(row)
        if report["confirmed"] is not False or not report["passed"]:
            continue
        ordinal=len(records)+1
        code=INDEX.get(ordinal,"C")
        key=(report["model"],report["domain"],report["sim_id"])
        groups[key].append(ordinal)
        records.append({"ordinal":ordinal,"line":line,"code":code,
                        "judge_reason_sha256":sha256(report["judge_reasoning"].encode()).hexdigest(),
                        "model":report["model"],"domain":report["domain"],"tool":report["tool"]})
    assert len(records)==159 and len(groups)==108
    for subset in groups.values():
        for k in subset:
            records[k-1]["same_trajectory"]=subset
    return {"source":SOURCE,"sha256":frozen["sha256"], "codes":Counter(r["code"] for r in records),
            "distinct_trajectories_by_code":{c:sum(any(records[k-1]["code"]==c for k in sub)
                                                   for sub in groups.values()) for c in "ABCD"},
            "rows":records}


if __name__=="__main__":
    result=summarize()
    print(result["codes"],result["distinct_trajectories_by_code"])
    for r in result["rows"]:
        if r["code"] in "AD":
            print(r["line"],r["ordinal"],r["same_trajectory"],r["model"],r["tool"])
    (ROOT/"reason_review.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
