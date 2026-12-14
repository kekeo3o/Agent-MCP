"""Labels and post-hoc placebo are outside the unlabeled static scorer."""
from collections import Counter
import json
from triage import HERE, audit_one, main

POSITIVES={"student_database/duplicate_name","threestudio/requirements_completion","votenet/debugging"}


def score(rows,rule):
    counts={k:0 for k in ["TP","FP","FN","TN"]}
    for r in rows:
        pred=r[rule]
        true=r["task"] in POSITIVES
        cell=("T" if pred==true else "F") + ("P" if pred else "N")
        counts[cell]+=1
    return counts


if __name__=="__main__":
    rows=main()
    tasks=[r["task"] for r in rows]
    assert len(tasks)==10 and POSITIVES <= set(tasks)
    stats={s:score(rows,s) for s in ("changed","value_rule","nonnumeric_rule")}
    others=[]
    for task in tasks:
        for peer in tasks:
            if task!=peer:
                res=audit_one(task,peer)
                others.append({"task":task,"other_verifier":peer,"hit":res["value_rule"],
                               "matches":[[m["kind"],m["value"]] for m in res["matches"]]})
    stats["different_dev_verifier"]={"tested":len(others),"hit":sum(o["hit"] for o in others),
                                    "hits":[o for o in others if o["hit"]]}
    (HERE/"scores.json").write_text(json.dumps(stats,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps(stats,indent=2))
