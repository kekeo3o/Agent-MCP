"""Audit already published MCPMark filesystem rollouts. All transcripts are inert data."""
import collections
import csv
import hashlib
import json
from pathlib import Path
import posixpath
import random

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ARCHIVE = ROOT / "mcp-routing-inertia/data/raw/phase3/mcpmark_logs"
READS = {"read_text_file", "read_multiple_files", "list_directory", "directory_tree",
         "get_file_info", "list_directory_with_sizes", "search_files", "list_allowed_directories"}
MUTATIONS = {"write_file": "Successfully wrote", "create_directory": "Successfully created",
             "move_file": "Successfully moved", "edit_file": "```diff"}


def events(messages):
    outputs = {m["call_id"]:m["output"] for m in messages if m.get("type") == "function_call_output"}
    seq = []
    for m in messages:
        if m.get("type") != "function_call":
            continue
        raw = outputs[m["call_id"]]
        text = json.loads(raw)["text"]
        args = json.loads(m.get("arguments") or "{}")
        name = m["name"]
        mut = name in MUTATIONS and text.startswith(MUTATIONS[name]) and not args.get("dryRun",False)
        seq.append(dict(name=name, args=args, text=text, mut=mut))
    return seq


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def audit(p):
    meta_file = p.with_name("meta.json")
    meta = json.loads(meta_file.read_bytes())
    seq = events(json.loads(p.read_bytes()))
    writes = [i for i,c in enumerate(seq) if c["mut"]]
    suffix = seq[writes[-1]+1:] if writes else []
    read_after = any(c["name"] in READS and not c["text"].startswith("Error") for c in suffix)
    target = None
    if writes:
        op=seq[writes[-1]]
        if op["name"] in {"write_file","edit_file","move_file"}:
            target=op["args"].get("destination",op["args"].get("path"))
    match=False
    for c in suffix:
        if not target or c["text"].startswith("Error"):
            continue
        if c["name"]=="read_text_file":
            match |= posixpath.normpath(c["args"]["path"]) == posixpath.normpath(target)
        elif c["name"]=="read_multiple_files":
            # The public server concatenates per-file results, including per-file errors.
            match |= any(posixpath.normpath(path)==posixpath.normpath(target)
                         and (path+":\n") in c["text"] and (path+": Error") not in c["text"]
                         for path in c["args"].get("paths",[]))
    return dict(task=p.parent.name, category=p.parent.name.split("__")[0],
                success=meta["execution_result"]["success"], model=meta["actual_model_name"],
                calls=len(seq), writes=len(writes), after_last_mutation=len(suffix),
                A=bool(writes),B=read_after,C=match,messages_sha256=sha(p),meta_sha256=sha(meta_file))


def stats(rows,key):
    counts=collections.Counter((r[key],r["success"]) for r in rows)
    tp,fp,fn,tn=(counts[(True,True)],counts[(True,False)],counts[(False,True)],counts[(False,False)])
    return dict(tp=tp,fp=fp,fn=fn,tn=tn,precision=tp/(tp+fp) if tp+fp else None,
                coverage=(tp+fp)/len(rows),recall=tp/(tp+fn) if tp+fn else None)


def summarize(rows):
    categories=sorted({r["category"] for r in rows})
    rng=random.Random(20261210)
    diffs=[]
    for _ in range(5000):
        groups=rng.choices(categories,k=len(categories))
        batch=[r for group in groups for r in rows if r["category"]==group]
        a=stats(batch,"A")["precision"]
        c=stats(batch,"C")["precision"]
        if a is not None and c is not None:
            diffs.append(c-a)
    diffs.sort()
    return dict(tasks=len(rows),categories=len(categories),rules={k:stats(rows,k) for k in "ABC"},
                bootstrap_seed=20261210,category_bootstrap_valid=len(diffs),
                percentile_2_5_97_5=[diffs[int(q*(len(diffs)-1))] for q in [.025,.975]] if diffs else None)


if __name__=="__main__":
    dev_manifest = ROOT / "mcp-routing-inertia/results/phase4/exp21_analysis/native8b_budget_v1/task_success_matrix.csv"
    with dev_manifest.open(encoding="utf8") as f:
        dev = sorted({row["task_id"].replace("/", "__") for row in csv.DictReader(f)})
    rows = [audit(ARCHIVE / task / "messages.json") for task in dev]
    manifest=json.loads((ARCHIVE/"manifest.json").read_bytes())
    assert len(rows)==10 and all(r["messages_sha256"] in {x["sha256"] for x in manifest} and
                                 r["meta_sha256"] in {x["sha256"] for x in manifest} for r in rows)
    # The previously computed public aggregate is fully determined by these anonymous
    # contingency cells. A rerun does not open the subsequently reserved transcripts.
    cells = json.loads((HERE / "round1_public_cells.json").read_bytes())
    pooled = [dict(category=c["stratum"], success=c["passed"], A=c["A"], B=c["B"], C=c["C"])
              for c in cells for _ in range(c["n"])]
    result=dict(summary=summarize(pooled),rows=rows,
                scope="Published aggregate for 30 archived trials. Individual rows restricted to the 10 previously opened development tasks.")
    (HERE/"round1.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    print(json.dumps(result["summary"],indent=2))
