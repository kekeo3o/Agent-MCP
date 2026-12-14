"""Rebuild the review subset from the frozen local originals. No network or model calls."""

import csv
import hashlib
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent
LAB = OUT.parent


def load(relative):
    return json.loads((LAB / relative).read_bytes())


def export_definitions():
    prior = LAB.parent / "information_fidelity/exp1_inspect"
    manifest = json.loads((prior / "sources.json").read_bytes())
    for name, copy in (("LICENSE", "LICENSE-tau2.txt"), ("src/tau2/domains/retail/tools.py", "retail-tools.py.txt")):
        content = (prior / "cache/native" / name).read_bytes()
        spec, = [r for r in manifest if r["side"] == "native" and r["path"] == name]
        assert hashlib.sha256(content).hexdigest() == spec["sha256"]
        (OUT / copy).write_bytes(content)
    content = (LAB / "airline/.cache/tools.py").read_bytes()
    spec, = [r for r in load("airline/source.json")["files"] if r["path"].endswith("/tools.py")]
    assert hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest() == spec["sha"]
    (OUT / "airline-tools.py.txt").write_bytes(content)


def export_tau():
    retail = load("repair/events.json")
    airline = load("airline/source.json")
    switches = load("repair/checked.json")["switches"]
    pairs = load("airline/pairs.json")
    assert retail["commit"] == airline["commit"]
    for domain, sources in [("retail", retail["sources"]), ("airline", airline["files"][:5])]:
        for index, spec in enumerate(sources):
            if domain == "retail":
                selected = {(task, i) for task in ("82", "83") for i in range(4)}
                selected.update((r["task"], r["trial"]) for r in switches if r["archive"] == index)
                blob = spec["blob"]
                path = LAB / ".cache/retail" / (blob + ".json")
            else:
                selected = {(r["task"], r["trial"]) for group in pairs for r in group
                            if r["model_id"] == index}
                blob = spec["sha"]
                path = LAB / "airline/.cache" / Path(spec["path"]).name
            if not selected:
                continue
            raw = path.read_bytes()
            assert hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == blob
            archive = json.loads(raw)
            archive["tasks"] = [t for t in archive["tasks"] if str(t["id"]) in {k[0] for k in selected}]
            archive["simulations"] = [r for r in archive["simulations"]
                                      if (r["task_id"], r["trial"]) in selected]
            assert len(archive["simulations"]) == len(selected)
            text = json.dumps(archive, indent=2, ensure_ascii=False) + "\n"
            (OUT / f"{domain}-{index}.json").write_bytes(text.encode())


def export_cells():
    # Retain only experimental outcomes and source digests. Exclude private data and task text.
    records = []
    for name in ("matrix013.json", "matrix.json"):
        path = "substitutes/" + name
        for r in load(path):
            records.append(dict(group="source", version=r["python_distribution"], task=r["task"],
                                condition=r["source"], coverage=r["gold_coverage"], matches=r["matched"],
                                evaluated=r["evaluated"], success=r["success"], passed=r["passed"],
                                failed=r["failed"], rejections=sum(r["errors"].values()), source=path))
    for folder in ("effects/initial_errors", "effects/results013", "substitutes/observations013"):
        for file in sorted((LAB / folder).glob("*.json")):
            path = file.relative_to(LAB).as_posix()
            r = load(path)
            group = "probe" if "observations" in folder else "effect"
            row = {k: r[k] for k in ("task", "coverage", "matches", "evaluated", "success", "passed",
                                     "failed", "dispatched", "targets", "exception") if k in r}
            records.append(dict(group=group, version=r.get("version", "0.1.3"),
                                condition=r.get("condition", r.get("route")), source=path, **row))
    fields = ["group", "version", "task", "condition", "coverage", "matches", "evaluated", "success",
              "passed", "failed", "rejections", "targets", "dispatched", "exception", "source", "sha256"]
    with (OUT / "cells.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        for row in records:
            row["sha256"] = hashlib.sha256((LAB / row["source"]).read_bytes()).hexdigest()
            writer.writerow(row)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O so that checks are active.")
    export_definitions()
    export_tau()
    export_cells()
