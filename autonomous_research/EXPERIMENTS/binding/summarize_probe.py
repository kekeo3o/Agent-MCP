"""Verify role mappings, numeric outcomes, and alternate equal-valued operands."""
from collections import Counter
from fractions import Fraction
import hashlib
import json
from round1 import ROOT, save


def value(operation, x, y):
    if operation=="subtract":
        return x-y
    return x/y if y else None


def main():
    pool=json.loads((ROOT/"round4_pairs.json").read_text(encoding="utf-8"))
    rows=pool[:8]
    checks={}
    for group,entries in [("pool",pool),("sample",rows)]:
        alt=0
        for row in entries:
            cond=row["conditions"]["released"]
            vals={x["handle"]:Fraction(x["result"]) for x in cond["history"]}
            answers=[[a,b] for a in vals for b in vals
                     if value(row["operator"],vals[a],vals[b])==Fraction(row["original_result"])]
            assert cond["answer"] in answers
            alt+=len(answers)>1
        checks[group]={"n":len(entries),"tasks_with_multiple_value_equivalent_handle_pairs":alt}
    out={"selection":checks,"models":Counter(),"http":Counter(),"usage":Counter(),"conditions":{},"by_task":{}}
    pairs=Counter()
    for row in rows:
        per_task={}
        for cond in ["released","legal_swap"]:
            source=ROOT/"api_probe_16"/f"{row['task']}-{cond}.json"
            event=json.loads(source.read_text(encoding="utf-8"))
            out["http"][str(event.get("status"))]+=1
            response=event.get("response",{})
            out["models"][response.get("model","unknown")]+=1
            for k in ("prompt_tokens","completion_tokens","total_tokens"):
                if k in (response.get("usage") or {}):
                    out["usage"][k]+=response["usage"][k]
            c=row["conditions"][cond]
            vals={x["handle"]:Fraction(x["result"]) for x in c["history"]}
            choice=event.get("choice") or []
            valid=len(choice)==2 and all(x in vals for x in choice)
            exact=choice==c["answer"]
            same=valid and value(row["operator"],vals[choice[0]],vals[choice[1]])==Fraction(row["original_result"])
            per_task[cond]={"protocol_valid":valid,"source":exact,"numeric":bool(same),"choice":choice}
            stats=out["conditions"].setdefault(cond,Counter())
            stats.update({"requests":1,"protocol_valid":int(valid),"exact":int(exact),"numeric":int(same),
                          "usage_record":int(bool(response.get("usage")))})
        pair_label=",".join(str(int(per_task[c]["source"])) for c in ("released","legal_swap"))
        pairs[pair_label]+=1
        out["by_task"][row["task"]]=per_task
    out["paired_exact_release_swap"]=pairs
    save("model_summary.json",out)
    print(json.dumps({k:v for k,v in out.items() if k!="by_task"},indent=2))


if __name__=="__main__":
    main()
