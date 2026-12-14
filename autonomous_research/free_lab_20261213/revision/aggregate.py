"""Offline checks of the feature tables. Renew exact WebLINX group counts with --phrases."""
from collections import Counter
import json
import sys

from extract import ROOT, TEST, process
from polarity import prior_pairs


def dataset(stem):
    return json.loads((ROOT/(stem+".json")).read_bytes())


def summary():
    web={}
    requested=[]
    previous=Counter()
    for split in TEST:
        d=dataset(split)
        p=dataset("polarity_"+split+"_followup")
        assert p["sha"]==d["source_sha256"]
        web[split]=d["stats"]
        counts=Counter()
        for e in p["events"]:
            polarity=e["polarity"]
            counts[polarity]+=1
            if not e["previous_nav"] or not e["q_mark"]:
                continue
            counts[polarity+"_after_question"]+=1
            if not e["verbs"]:
                continue
            counts[polarity+"_with_verb"]+=1
            match=any(set(z[2])&set(e["verbs"])for z in e["response"])
            counts[polarity+"_with_matching_click"]+=match
            if polarity=="no":
                requested.append({"split":split,"demo":e["demo"],"turn":e["turn"],
                                  "verbs":e["verbs"],"matching_click":match})
        web[split]["questions"]=counts
    d=dataset("polarity_abcd")
    paired={}
    for polarity in ("yes","no"):
        subset=[e for e in d["events"] if e["polarity"]==polarity]
        paired[polarity]={"n":len(subset),"with_verb":sum(bool(e["verbs"])for e in subset),
                          "with_verb_and_action":sum(bool(e["verbs"] and e["actions"])for e in subset)}
    temp=dataset("temporal_abcd")
    assert d["sha"]==temp["sha256"]
    temporal=Counter()
    for row in temp["rows"]:
        for c in row["claims"]:
            temporal[c["tense"]+"_"+c["position"]]+=1
            if c["position"]=="text_first" and c["tense"]!="planned":
                previous["any_customer"]+=bool(c["customer_between"])
                previous["closing"]+=bool(c["customer_closed_between"])
                previous["last"]+=bool(c["no_later_customer"])
    tau=dataset("temporal_tau")
    comparable=[e for e in tau["rows"] if e["count"]==1]
    assert all(e["receipt"] is not None and e["receipt"]<e["claim"] and e["error"] is False for e in comparable)
    timing={"n_simulations":tau["n_simulations"],"n_tasks":tau["n_tasks"],
            "status":Counter(e["position"]for e in tau["rows"]),
            "unique":Counter(e["tool"]for e in comparable),
            "runs":len({(e["task"],e["trial"]) for e in comparable}),
            "tasks":len({e["task"] for e in comparable})}
    return {"web":web,"interactions":requested, "abcd":paired, "temporal":temporal,
            "between":previous,"tau_claims":timing}


def templates(rows):
    seen_questions={}
    seen_answers={}
    out=[]
    for split in TEST:
        subset={(r["demo"],r["turn"]):r for r in rows if r["split"]==split}
        if not subset:
            continue
        sha,groups=process(split)
        assert sha==dataset(split)["source_sha256"]
        for demo,records in groups.items():
            seen=set()
            for row in sorted(records,key=lambda r:r["turn"]):
                key=(demo,row["turn"])
                for q,a in prior_pairs(row["action_history"] or ""):
                    if a in seen:
                        continue
                    seen.add(a)
                    if key not in subset or not a.startswith(("no","nah")):
                        continue
                    qid=seen_questions.setdefault((q,a),len(seen_questions))
                    aid=seen_answers.setdefault(a,len(seen_answers))
                    out.append({**subset[key],"qa_group":qid,"answer_group":aid})
    assert len(out)==len(rows)
    return {"n":len(out),"qa":len(seen_questions),"answers":len(seen_answers),"rows":out}


if __name__=="__main__":
    report=summary()
    (ROOT/"human_followup.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print({k:v for k,v in report.items() if k not in {"web","interactions"}})
    for k,v in report["web"].items():
        print(k,*(v[field] for field in ("demos","n_scheduled","eligible","user","lost","nav_only","nav_only_assent")),v["questions"])
    if "--phrases" in sys.argv:
        result=templates(report["interactions"])
        (ROOT/"phrase_groups.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
        print(result["n"],result["qa"],result["answers"])
