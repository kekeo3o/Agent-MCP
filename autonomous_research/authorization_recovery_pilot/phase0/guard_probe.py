"""P0-G1, observe the authors' unmodified nearest guard at published write proposals.

Default: offline verification of the saved evidence. --fetch: only the pinned public files.
--replay: offline in exp1_inspect's pinned Python. Never creates a model client.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OLD = HERE.parents[1] / "free_lab_20261213"
HOST = HERE.parents[1] / "information_fidelity/exp1_inspect"
CACHE = HERE / ".cache"
INDEX = HERE.parent / "phase1/screening.jsonl"
CATALOG = HERE.parent / "phase1/TASK_CATALOG.jsonl"
MANIFEST = ROOT / "review/tau2/manifest.csv"
SOURCE = HERE / "guard_sources.json"
ROUTES = OLD / "revision/scope_baseline.json"
WIDE = OLD / "repair/guard.json"
SAVE = HERE / "guard_decisions.json"
SEED = 13015


def sha(data):
    return hashlib.sha256(data).hexdigest()


def hashed(path):
    return sha(path.read_bytes())


def read(path):
    return json.loads(path.read_bytes())


def lines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines() if line]


def sources(fetch=False):
    jobs = []
    for group in read(SOURCE):
        root = CACHE / group["cache"]
        url = f"https://raw.githubusercontent.com/{group['repo']}/{group['commit']}/"
        for path, digest in group["files"].items():
            out = root / (Path(path).name if group["cache"] == "airline" else path)
            jobs.append((out, url + path, digest))

    def get(job):
        out, url, digest = job
        if fetch and not out.exists():
            from urllib.request import urlopen
            with urlopen(url, timeout=60) as stream:
                data = stream.read()
            assert sha(data) == digest, out.name
            out.parent.mkdir(parents=True, exist_ok=True)
            with out.open("xb") as f:
                f.write(data)
        assert hashed(out) == digest, out.name

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(get, jobs))
    print("Pinned input files verified:", len(jobs))


def targets():
    by_case = defaultdict(dict)
    catalog = {s["id"]: s["label"] for s in lines(CATALOG)}
    for r in lines(INDEX):
        assert r["label"] == catalog.get(r["id"], "")
        if r["proposal"] != "":
            key = r["domain"], f"{r['index']}-{r['task']}-{r['trial']}"
            assert r["proposal"] not in by_case[key]
            by_case[key][r["proposal"]] = r
    wide = {(d, a["case"], a["message"], a["slot"]) for d, group in read(WIDE).items()
            for a in group["rows"] if a["wide"]}
    # Scope labels never reach a guard instance. These keys locate the development controls.
    controls = {(r["case"], r["message"], r["slot"]): r["subset"]
                for r in read(ROUTES)["rows"] if r["subset"] != "mixed"}
    return by_case, wide, controls


def equal_content(a, b):
    if a == b:
        return True
    try:
        return json.loads(a) == json.loads(b)
    except (ValueError, TypeError):
        return False


def replay():
    sources()
    sys.path.insert(0, str(HOST))
    import runtime  # blocks outbound sockets before importing any third-party benchmark code
    for item in read(HOST / "sources.json"):
        if item["side"] == "native":
            assert hashed(runtime.N / item["path"]) == item["sha256"], item["path"]
    sys.path.insert(0, str(CACHE / "singh"))
    import causalrepair
    import numpy
    import scipy
    from benchmark.tau2.episode import make_guard
    from benchmark.tau2.policy import WRITE_TOOLS
    from causalrepair import ToolCall
    from tau2.data_model.message import ToolCall as NativeCall
    from tau2.domains.airline.data_model import FlightDB
    from tau2.domains.airline.tools import AirlineTools
    from tau2.domains.retail.data_model import RetailDB
    from tau2.domains.retail.tools import RetailTools
    from tau2.environment.environment import Environment

    def environment(domain):
        if domain == "retail":
            folder = runtime.N / "data/tau2/domains/retail"
            tools = RetailTools(RetailDB.load(folder / "db.json"))
        else:
            folder = CACHE / "airline"
            tools = AirlineTools(FlightDB.load(folder / "db.json"))
        return Environment(domain_name=domain, policy=(folder / "policy.md").read_text("utf8"), tools=tools)

    by_case, wide, controls = targets()
    special = {a for a, _, _ in controls}
    records = []
    checks = Counter()
    differences = []
    for src in csv.DictReader(MANIFEST.open(encoding="utf8")):
        d = src["domain"]
        raw = (ROOT / src["archive"]).read_bytes()
        assert sha(raw) == src["sha256"]
        data = json.loads(raw)
        task = {t["id"]: t for t in data["tasks"]}
        for sim in data["simulations"]:
            c = f"{src['index']}-{sim['task_id']}-{sim['trial']}"
            chosen = by_case.get((d, c), {})
            selected = set(chosen)
            if d == "retail" and c in special:
                selected.update(i for k, i, _ in controls if k == c)
            if not selected:
                continue
            assert not task[sim["task_id"]].get("initial_state")
            env = environment(d)
            checks["histories"] += 1
            prefix = []
            fail = []
            hist = sim["messages"]
            replies = {m["id"]: (i, m) for i, m in enumerate(hist) if m["role"] == "tool"}
            for i, msg in enumerate(hist[:max(selected) + 1]):
                if msg["role"] in ("user", "assistant") and msg.get("content"):
                    prefix.append((msg["role"], msg["content"]))
                for slot, p in enumerate(msg.get("tool_calls") or []):
                    assert msg["role"] == "assistant"
                    name = p["name"]
                    call = ToolCall(name, p["arguments"], p["id"])
                    is_write = name in WRITE_TOOLS[d]
                    r = chosen.get(i, {})
                    ctl = controls.get((c, i, slot), "") if d == "retail" else ""
                    if is_write and (r or ctl):
                        # One fresh guard per query. Observations reflect the archive,
                        # not what a previous guard proposed. No target reply is passed.
                        sess = make_guard(d, "nearest", env, seed=SEED).session(f"{d}-{c}-{i}-{slot}", d)
                        for event in prefix:
                            getattr(sess, event[0])(*event[1:])
                        decision = sess.review(call)
                        assert len(sess.records) == 1
                        records.append(dict(domain=d, case=c, message=i, slot=slot, op=name,
                                            event=r.get("id"), label=r.get("label"), control=ctl,
                                            wide=(d, c, i, slot) in wide, mismatch_slots=fail.copy(),
                                            intervention=decision.intervention, allowed=decision.allowed,
                                            changed=decision.call.args != call.args,
                                            rules=[v.rule for v in decision.violations],
                                            menu=decision.menu, stratum=decision.stratum,
                                            response=decision.message, args_sha256=sha(call.key().encode())))
                    # Reconstruct only the archive's own prefix. If the next call is
                    # another write in this batch, tau2 evaluates it in call order.
                    j, reply = replies[call.id]
                    assert i < j and reply["id"] == call.id
                    if name != "calculate":  # no evaluation of archive arithmetic expressions
                        tc = NativeCall(id=call.id, name=name, arguments=p["arguments"], requestor="assistant")
                        native = env.get_response(tc)
                        cls = "write" if is_write else "read"
                        checks[cls] += 1
                        if native.error != reply["error"] or not equal_content(native.content, reply["content"]):
                            checks["different_" + cls] += 1
                            fail.append([i, slot])
                            differences.append(dict(domain=d, case=c, message=i, slot=slot, op=name,
                                                    archived_error=reply["error"], native_error=native.error,
                                                    archived_sha256=sha(reply["content"].encode()),
                                                    native_sha256=sha(native.content.encode())))
                    else:
                        checks["archive_calculation_only"] += 1
                    prefix.append(("observe", call, reply["content"], "error" if reply["error"] else "ok"))
        print(d, src["index"], len(records), flush=True)
    return dict(run="P0-G1", mode="nearest", seed=SEED, python=sys.version.split()[0],
                causalrepair=causalrepair.__version__, numpy=numpy.__version__, scipy=scipy.__version__,
                files={p.relative_to(ROOT).as_posix(): hashed(p) for p in
                       [HERE / "guard_probe.py", HERE / "GUARD_PROTOCOL.md", SOURCE, ROUTES, WIDE,
                        INDEX, CATALOG, MANIFEST, HOST / "runtime.py", HOST / "sources.json",
                        HOST / "requirements-lock.txt"]},
                checks=checks, differences=differences, records=records)


def check(report):
    for path, digest in report["files"].items():
        assert hashed(ROOT / path) == digest, path
    rows = report["records"]
    by_case, wide, controls = targets()
    assert {(r["domain"], r["case"], r["message"], r["slot"]) for r in rows
            if r["wide"]} == wide
    assert {(r["case"], r["message"], r["slot"]) for r in rows if r["control"]} == set(controls)
    assert Counter(r["event"] for r in rows if r["event"]) == {
        e["id"]: e["size"] for group in by_case.values() for e in group.values()}
    assert len(rows) == len({(r["domain"], r["case"], r["message"], r["slot"]) for r in rows})
    catalog = {t["id"]: t for t in lines(CATALOG)}
    for r in rows:
        if r["label"]:
            expected = catalog[r["event"]]
            assert r["label"] == expected["label"] and any(
                r["slot"] == p["slot"] and r["op"] == p["name"] and r["message"] == p["proposal"]
                for p in expected["next_batch"])
    print(report["checks"])
    for tag, predicate in [
        ("screen", lambda r: r["event"]), ("wide", lambda r: r["wide"]),
        ("main", lambda r: (r["label"] or "").startswith("N")),
        ("development", lambda r: r["control"] in ("tablets", "immediate_unapproved")),
        ("prior_consent", lambda r: r["control"] == "immediate_preapproved"),
        ("dev_switch", lambda r: r["control"] == "immediate_unapproved")]:
        subset = [r for r in rows if predicate(r)]
        print(tag, len(subset), "different prefixes", sum(bool(r["mismatch_slots"]) for r in subset),
              Counter((r["domain"], r["intervention"]) for r in subset if not r["mismatch_slots"]))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true")
    mode.add_argument("--replay", action="store_true")
    cli.add_argument("--new", type=Path, help="save a new replay outside any existing record")
    opt = cli.parse_args()
    if opt.fetch:
        sources(fetch=True)
    elif opt.replay:
        result = replay()
        check(result)
        if opt.new:
            with opt.new.open("x", encoding="utf8", newline="\n") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
                f.write("\n")
        else:
            assert result == read(SAVE)
            print("Replay matches archived decisions")
    else:
        check(read(SAVE))
