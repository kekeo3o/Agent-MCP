"""Rebuild corpus counts and the stratified question/evidence annotation sheet."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import urllib.request

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent
REV = "1908d6afbbead072334abe2965f91bd2709910ab"
DIGEST = "c20b638ca82b21d04fe12e14ff417ad05153d4d215a65de54497fca4e972f7c6"
URL = f"https://huggingface.co/datasets/hotpotqa/hotpot_qa/resolve/{REV}/distractor/validation-00000-of-00001.parquet?download=true&rev=1908d6af"


def main():
    path=ROOT/"cache/dev.parquet"
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        with urllib.request.urlopen(URL,timeout=90) as resp:
            content=resp.read()
        if hashlib.sha256(content).hexdigest()!=DIGEST:
            raise ValueError("Dataset digest mismatch")
        path.write_bytes(content)
    assert hashlib.sha256(path.read_bytes()).hexdigest()==DIGEST
    rows=pq.read_table(path).to_pylist()
    pools=defaultdict(list)
    for r in rows:
        if r["type"]=="comparison" and r["answer"] in {"yes","no"}:
            has_both=bool(re.search(r"\bboth\b",r["question"],re.I))
            pools[f"{r['answer']}_{'both' if has_both else 'other'}"].append(r)
    summary={"revision":REV,"sha256":DIGEST,"source":URL,"license":"CC BY-SA 4.0 (HotpotQA)",
             "records":len(rows),"types":dict(Counter(r["type"] for r in rows)),
             "yn_comparison_strata":{g:len(rs) for g,rs in pools.items()}}
    sample=[]
    for group,n in (("no_both",24),("yes_both",8),("no_other",8),("yes_other",8)):
        rank=lambda r:hashlib.sha256(("controls-v1/"+r["id"]).encode()).digest()
        for r in sorted(pools[group],key=rank)[:n]:
            c=r["context"];facts=r["supporting_facts"]
            paragraphs=dict(zip(c["title"],c["sentences"]))
            cited=[(title,paragraphs[title][idx]) for title,idx in zip(facts["title"],facts["sent_id"])]
            sample.append({"index":len(sample)+1,"id":r["id"],"group":group,"q":r["question"],"evidence":cited})
    (ROOT/"corpus_sample.json").write_text(json.dumps(sample,indent=2,ensure_ascii=False),encoding="utf8")
    (ROOT/"corpus_counts.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding="utf8")
    print(summary["types"],summary["yn_comparison_strata"],"sample",len(sample))


if __name__=="__main__":
    main()
