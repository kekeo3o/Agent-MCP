"""Static, teacher-forced source audit. Dataset code and tools are never executed."""
import collections
import hashlib
import json
import re
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
REF = re.compile(r"^\$(\w+)\.(\w+)\$$")


def records():
    for row in pq.read_table(DATA / "nestful.parquet").to_pylist():
        yield row, json.loads(row["output"]), {d["name"]: d for d in json.loads(row["tools"])}


def save(name, obj):
    (ROOT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_ref(value):
    match = REF.fullmatch(value) if isinstance(value, str) else None
    return ("$" + match[1], match[2]) if match else None


def refs_in(value):
    if isinstance(value, (list, dict)):
        children = value.values() if isinstance(value, dict) else value
        return sum(refs_in(x) for x in children)
    return int(bool(parse_ref(value)))


def main():
    counts = collections.Counter()
    examples = []
    task_counts = collections.Counter()
    functions = collections.Counter()
    for row, calls, docs in records():
        candidates = []
        flags = set()
        counts["tasks"] += 1
        counts["calls"] += len(calls)
        for i, call in enumerate(calls):
            for name, value in call["arguments"].items():
                ref = parse_ref(value)
                if not ref:
                    counts["ignored_container_refs"] += refs_in(value)
                    continue
                counts["direct_refs"] += 1
                original = [k for k,c in enumerate(candidates) if c[:2] == ref]
                if len(original) != 1:
                    counts["unresolved_gold"] += 1
                    continue
                gold = candidates[original[0]]
                same = [c for c in candidates if c[1:3] == gold[1:3] and c[2]]
                if not same:
                    counts["missing_declared_type"] += 1
                    continue
                flags.add("any")
                counts["scorable"] += 1
                counts["latest_call_correct"] += int(i - gold[3] == 1)
                counts["typed_latest_correct"] += int(same[-1] == gold)
                if len(same) >= 2:
                    flags.add("ambiguous")
                    counts["ambiguous"] += 1
                    counts["ambiguous_latest_correct"] += int(same[-1] == gold)
                    functions[call["name"]] += 1
                    if same[-1] != gold:
                        flags.add("nonlatest_in_ambiguous")
                examples.append({"task":row["sample_id"], "call_index":i, "arg":name,
                                 "callee":call["name"], "field":gold[1], "declared_type":gold[2],
                                 "gold_index":gold[3], "candidate_indices":[c[3] for c in same]})
            output = docs.get(call["name"], {}).get("output_parameters") or {}
            for field, spec in output.items():
                typ = spec.get("type", "") if isinstance(spec, dict) else ""
                candidates.append((call["label"], field, str(typ).strip().lower(), i))
        task_counts.update(flags)
    result = {"counts":counts, "task_counts":task_counts, "ambiguous_consumer_frequency":functions,
              "data_sha256":hashlib.sha256((DATA/"nestful.parquet").read_bytes()).hexdigest()}
    save("round1.json", result)
    (ROOT/"round1_edges.jsonl").write_text("".join(json.dumps(x)+"\n" for x in examples), encoding="utf-8")
    print(json.dumps({"counts":counts,"task_counts":task_counts}, indent=2))

if __name__ == "__main__":
    main()
