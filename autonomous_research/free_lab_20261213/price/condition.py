"""Trace hard-coded product condition in a public archive. No web or model execution."""
from __future__ import annotations

from collections import Counter, defaultdict
import json
import re

from audit import ROOT, ADDITIONAL, file, check, norm, text, reference, write

STRICT = re.compile(r"\b(used|refurbished|pre[ -]?owned|reconditioned)\b",re.I)
BOUNDARY = re.compile(r"\b(renewed|open[ -]?box)\b",re.I)
QUESTION = re.compile(r"\b(new|used|refurbished|pre[ -]?owned|reconditioned|renewed|open[ -]?box|condition|unopened|second[ -]?hand)\b",re.I)
NEW = "https://schema.org/NewCondition"


def extract():
    records=[]
    ref=reference()
    queries={}
    groups=Counter()
    unparsed=Counter()
    for path in ADDITIONAL:
        if "/nlweb/" not in path or "/sonnet/" in path:
            continue
        data=file(path).read_bytes()
        check(path,data)
        cases=json.loads(data)["results"]
        assert len(cases)==91
        for record in cases:
            task_id=record["task_id"]
            condition=QUESTION.search(text(record["task"]))
            if condition:
                queries[task_id]=text(record["task"])
            split="discovery" if task_id in ref else "extension"
            groups[(path,split)]+=1
            assert "evaluation_urls" in record or "parsed_response" in record
            submitted=set(map(norm,record.get("evaluation_urls",record.get("parsed_response")) or []))
            for idx,call in enumerate(record.get("tool_calls",[]),1):
                if call["tool_type"]!="search":
                    continue
                try:
                    raw=json.loads(call["tool_output_raw"])
                except (TypeError,ValueError):
                    unparsed[path]+=1
                    continue
                for rank,item in enumerate(raw.get("offers") or [],1):
                    schema=item.get("schema_object") or {}
                    offer=schema.get("offers") or {}
                    label=item["name"]
                    url=norm(item["url"])
                    state=offer.get("itemCondition")
                    strong=STRICT.search(label)
                    weak=BOUNDARY.search(label)
                    records.append({"split":split,"path":path,"task":task_id,"call":idx,"rank":rank,
                                    "url":url,"name":label,"state":state,"price":offer.get("price"),
                                    "currency":offer.get("priceCurrency"),
                                    "strict":strong.group().lower() if strong else None,
                                    "boundary":weak.group().lower() if weak else None,
                                    "keyword_request":bool(condition),"submitted":url in submitted})
    return records,queries,dict(unparsed), [{"path":k[0],"split":k[1],"tasks":v} for k,v in sorted(groups.items())]


def counts(rows):
    new=[r for r in rows if r["state"]==NEW]
    conflicts=[r for r in new if r["strict"]]
    return {"offers":len(rows),"unique":len(set(r["url"] for r in rows)),
            "currencies":Counter(str(r["currency"]) for r in rows),
            "new":len(new),"new_unique":len(set(r["url"] for r in new)),
            "boundary_only_unique":len(set(r["url"] for r in new if r["boundary"] and not r["strict"])),
            "strict":len(conflicts),"strict_unique":len(set(r["url"] for r in conflicts)),
            "strict_tasks":len(set(r["task"] for r in conflicts)),
            "strict_run_tasks":len(set((r["path"],r["task"]) for r in conflicts)),
            "strict_and_selected":len(set((r["path"],r["task"],r["url"]) for r in conflicts if r["submitted"])),
            "strict_and_keyword":len(set((r["path"],r["task"],r["url"]) for r in conflicts if r["keyword_request"])),
            "strict_and_selected_and_keyword":len(set((r["path"],r["task"],r["url"]) for r in conflicts if r["keyword_request"] and r["submitted"]))}


def analyze():
    rows,queries,unparsed,groups=extract()
    assert len(groups)==10
    initial=[r for r in rows if r["split"]=="discovery"]
    known=set(r["url"] for r in initial)
    other=[r for r in rows if r["split"]=="extension"]
    fresh=[r for r in other if r["url"] not in known]
    items=defaultdict(list)
    for record in rows:
        items[record["url"]].append(record)
    candidates=[]
    for url,obs in sorted(items.items()):
        first=next((x for x in obs if x["state"]==NEW and (x["strict"] or x["boundary"])),None)
        if first:
            candidates.append({"first":first,
                               "same_title_in_absent_state":any(x["name"]==first["name"] and not x["state"] for x in obs),
                               "strict_selected_or_keyword":[x for x in obs if x["state"]==NEW and x["strict"] and
                                                            (x["submitted"] or x["keyword_request"])]})
    return {"groups":groups,"unparsed":unparsed,"request_term_hits":queries,
            "summary":{k:counts(v) for k,v in [
                ("all",rows),("discovery",initial),("extension",other),("extension_unseen_urls",fresh)]},
            "by_run":{path:counts([r for r in rows if r["path"]==path]) for path in sorted({r["path"] for r in rows})},
            "candidates":candidates}


if __name__=="__main__":
    data=analyze()
    write("condition.json",data)
    print(data["summary"])
    print(list(data["request_term_hits"]))
    for r in data["candidates"]:
        c=r["first"]
        if c["strict"]:
            print(c["split"],c["strict"],r["same_title_in_absent_state"],c["name"][:130])
