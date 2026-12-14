"""Compare public retrieval sets to simulated AppWorld reference trajectories."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

from prepare import ALT, CACHE, HERE, RUNTIME

DATA = RUNTIME / "data"


def read(path):
    return json.loads(path.read_bytes())


def endpoint_index():
    routes = defaultdict(list)
    for file in (DATA / "api_docs/openapi").glob("*.json"):
        for path, methods in read(file)["paths"].items():
            pattern = re.sub(r"\{[^}]+\}", "[^/]+", path)
            for method, operation in methods.items():
                key = operation["operationId"].replace("__", ".")
                routes[method].append((path.count("{"), re.compile(pattern), key))
    return {method: sorted(rules, key=lambda r: r[0]) for method, rules in routes.items()}


def trace_set(path, index):
    if not path.is_file():
        return None
    calls = read(path)
    selected = set()
    for call in calls:
        url = call["url"].partition("?")[0]
        matches = [(weight, key) for weight, pattern, key in index[call["method"].lower()]
                   if pattern.fullmatch(url)]
        if not matches or (len(matches) > 1 and matches[0][0] == matches[1][0]):
            raise ValueError(f"Unresolved API in {path.parent.parent.name}")
        selected.add(matches[0][1])
    return {key for key in selected if not key.startswith("supervisor.")}


def load_rows():
    with ZipFile(CACHE / "in_n_out.zip") as archive:
        raw = archive.read("data/appworld/tool_retrieval/retrieval_test_data.json")
    assert hashlib.sha256(raw).hexdigest() == "0bdf7591a98d559fa6e00cbbd43274b56a4509f416ad2b8a99483e21e3138133"
    return json.loads(raw)


def align():
    lookup = {p.parent.name: read(p) for p in (DATA / "tasks").glob("*/specs.json")}
    split = {task: file.stem for file in (DATA / "datasets").glob("*.txt")
             for task in file.read_text("utf-8").splitlines() if task}
    index = endpoint_index()
    records = []
    for row_number, row in enumerate(load_rows(), 1):
        hits = [task for task, spec in lookup.items()
                if row["query"].endswith(spec["instruction"])
                and spec["supervisor"]["email"] in row["query"]]
        assert len(hits) == 1
        task = hits[0]
        params = row["api_dependency"]
        slots = [(tool, name, sources) for tool, fields in params.items() for name, sources in fields.items()]
        labels = set(params).union(*(sources for _, _, sources in slots))
        labels = {key for key in labels if not key.startswith("supervisor.")}
        trajectory = trace_set(DATA / "tasks" / task / "ground_truth/api_calls.json", index)
        entry = {
            "index": row_number, "task": task, "family": task.split("_")[0], "split": split[task],
            "params": len(slots), "multi": [slot for slot in slots if len(slot[2]) > 1],
            "retrieval_set": sorted(labels),
            "dependency_digest": hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest(),
            "trace_available": trajectory is not None,
        }
        if trajectory is not None:
            entry.update(reference_only=sorted(trajectory - labels), labels_only=sorted(labels - trajectory),
                         same_set=trajectory == labels, reference_size=len(trajectory))
        records.append(entry)
    assert len({r["task"] for r in records}) == len(records) == 492
    return records


def summary(records):
    available = [r for r in records if r["trace_available"]]
    families = defaultdict(list)
    for r in records:
        families[r["family"]].append(r)
    return {
        "tasks":len(records), "params":sum(r["params"] for r in records),
        "multi_params":sum(len(r["multi"]) for r in records), "multi_tasks":sum(bool(r["multi"]) for r in records),
        "families":len(families), "families_with_identical_labels":sum(
            len({tuple(r["retrieval_set"]) for r in group}) == 1 for group in families.values()),
        "families_with_identical_dependencies":sum(
            len({r["dependency_digest"] for r in group}) == 1 for group in families.values()),
        "trace_tasks":len(available),
        "exact":sum(r["same_set"] for r in available),
        "reference_has_extra":sum(bool(r["reference_only"]) for r in available),
        "labels_have_extra":sum(bool(r["labels_only"]) for r in available),
        "both_have_extra":sum(bool(r["reference_only"] and r["labels_only"]) for r in available),
        "by_variant":{k:dict(Counter(r["same_set"] for r in available if r["task"].endswith(k))) for k in ("_1","_2","_3")},
        "families_with_different_traces":sum(
            len({tuple(sorted((set(r['retrieval_set']) - set(r['labels_only'])) | set(r['reference_only'])))
                 for r in group if r["trace_available"]}) > 1 for group in families.values()),
    }


if __name__ == "__main__":
    rows = align()
    totals = {"all":summary(rows)}
    for name in sorted({r["split"] for r in rows}):
        totals[name] = summary([r for r in rows if r["split"] == name])
    result = {"summary":totals,"records":rows}
    (HERE / ("alignment013.json" if ALT else "alignment.json")).write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(totals, indent=2))
