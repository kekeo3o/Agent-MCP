"""Check the review subset without caches, network, third-party libraries or file writes."""

import csv
import hashlib
import json
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
LOCAL_ONLY = {"substitutes/" + name + ".json" for name in ("matrix", "matrix013", "alignment", "alignment013")}
LOCAL_ONLY.update("rank/" + model + suffix + ".npz"
                  for model in ("bm25", "bge") for suffix in ("", "_controls", "_headers"))


def load(relative):
    return json.loads((LAB / relative).read_bytes())


def digest(obj, ascii_only=False):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=ascii_only).encode()).hexdigest()


def cases(domain, indexes):
    return {(i, r["task_id"], r["trial"]): r for i in indexes
            for r in load(f"sharing/{domain}-{i}.json")["simulations"]}


def check_archives():
    root = LAB.parents[1]
    with (root / "review/tau2/manifest.csv").open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    expected = {"retail": [r["blob"] for r in load("repair/events.json")["sources"]],
                "airline": [r["sha"] for r in load("airline/source.json")["files"][:5]]}
    assert len(rows) == 10 and {r["git_blob_sha"] for r in rows} == set(expected["retail"] + expected["airline"])
    for row in rows:
        domain, index = row["domain"], int(row["index"])
        blob = expected[domain][index]
        assert row["archive"] == f"review/tau2/archives/{blob}.json"
        raw = (root / row["archive"]).read_bytes()
        assert len(raw) == int(row["bytes"])
        assert hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == blob == row["git_blob_sha"]
        assert hashlib.sha256(raw).hexdigest() == row["sha256"]
        archive = json.loads(raw)
        assert len(archive["simulations"]) == int(row["simulations"]) == (456 if domain == "retail" else 200)
        subset = LAB / f"sharing/{domain}-{index}.json"
        if subset.exists():
            selected = json.loads(subset.read_bytes())
            assert selected["info"] == archive["info"]
            assert all(task in archive["tasks"] for task in selected["tasks"])
            assert all(run in archive["simulations"] for run in selected["simulations"])


def check_runs():
    upstream = load("../information_fidelity/exp1_inspect/sources.json")
    for source, snapshot in (("LICENSE", "LICENSE-tau2.txt"), ("src/tau2/domains/retail/tools.py", "retail-tools.py.txt")):
        spec, = [r for r in upstream if r["side"] == "native" and r["path"] == source]
        assert hashlib.sha256((LAB / "sharing" / snapshot).read_bytes()).hexdigest() == spec["sha256"]
    spec, = [r for r in load("airline/source.json")["files"] if r["path"].endswith("/tools.py")]
    raw = (LAB / "sharing/airline-tools.py.txt").read_bytes()
    assert hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == spec["sha"]
    retail = cases("retail", range(5))
    airline = cases("airline", (1, 2, 3))
    assert (len(retail), len(airline)) == (49, 6)
    for row in load("repair/regrade.json"):
        run = retail[row["model_index"], row["task"], row["trial"]]
        assert row["messages_sha256"] == digest(run["messages"])
        assert row["published"] == row["original"] == run["reward_info"]["reward"]
    for row in load("repair/checked.json")["switches"]:
        messages = retail[row["archive"], row["task"], row["trial"]]["messages"]
        hashes = []
        for i in (row["proposal"], row["registered"] - 1):
            call, result = messages[i]["tool_calls"][0], messages[i + 1]
            assert call["id"] == result["id"]
            hashes.extend([digest(call["arguments"]), digest(result["content"])])
        assert row["hashes"] == hashes
    for group in load("airline/pairs.json"):
        for row in group:
            run = airline[row["model_id"], row["task"], row["trial"]]
            messages = run["messages"]
            actions = []
            for i, j in [(row["at"], row["reply"]), (row["next_at"], row["reply2"])]:
                result = messages[j]
                call, = [c for c in messages[i]["tool_calls"] if c["id"] == result["id"]]
                actions.append((call["name"], call["arguments"], result["content"]))
            assert row["matching_key"] == digest(actions, ascii_only=True)
            assert row["reward"] == run["reward_info"]["reward"]
            assert row["user_between"] == [i for i in range(row["reply"] + 1, row["next_at"])
                                             if messages[i]["role"] == "user"]


def check_cells():
    with (LAB / "sharing/cells.csv").open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for version in ("0.1.3", "0.1.3.post1"):
        cells = [r for r in rows if r["group"] == "source" and r["version"] == version]
        assert len(cells) == 36 and all(r["success"] == r["matches"] for r in cells)
        assert sum(r["success"] == "True" for r in cells) == 12
        assert sum(r["success"] == "True" and r["coverage"] == "1" for r in cells) == 4
    assert sum(r["exception"] == "KeyError" for r in rows) == 6
    cells = [r for r in rows if r["group"] == "effect" and r["evaluated"] == "True"]
    assert len(cells) == 24 and sum(r["success"] == "True" for r in cells) == 9
    assert sum(r["group"] == "probe" for r in rows) == 51


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O so that checks are active.")
    manifest = load("verification.json")["evidence_files"]
    for path, expected in manifest.items():
        if path not in LOCAL_ONLY:
            assert hashlib.sha256((LAB / path).read_bytes()).hexdigest() == expected, path
    check_archives()
    check_runs()
    check_cells()
    print("OK", len(manifest.keys() - LOCAL_ONLY), "shared hashes, 10 archives, 55 selected runs, 153 cells/probes.")
