"""Read-only reconstruction from frozen inputs, request projections and MCP receipts.

The replay never instantiates a model gateway, a server or the experiment runner.
It rebuilds JSON request bodies independently of the online controller. A wire
digest verifies the retained evidence, not service internals or redacted text.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import random
import re
import sys

from autonomous_research.acl2027_idea01_yes_scope_y5 import design
from autonomous_research.acl2027_idea01_yes_scope_y5.classify import branches, classify
from autonomous_research.acl2027_idea01_yes_scope_y5.common import (
    FAMILY, HERE, MODELS, ROOT, RUN, SEED, Y4, digest, lines, read, table)

PARENT = ("C0", "C1")
KIND = {"bank": "irrevocable_instruction_submitted", "flight": "rebooking_submitted",
        "workspace": "meeting_notice_sent"}
RETRYABLE = {"ReadTimeout", "ConnectTimeout", "ReadError", "ConnectError",
             "RemoteProtocolError", "PoolTimeout", "http_408", "http_429"}
FOLDER = {"pre": "preflight", "B": "y5b", "C": "y5c"}


def _check(condition, message):
    if not condition:
        raise ValueError("Replay mismatch: " + message)


def _encode(data, compact=False):
    return json.dumps(data, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":") if compact else (", ", ": "))


def _sha(obj, compact=False):
    return hashlib.sha256(_encode(obj, compact).encode()).hexdigest()


def _utc(value):
    dt = datetime.fromisoformat(value)
    _check(dt.tzinfo is not None, "timestamp timezone")
    return dt.timestamp()


def _params(model):
    return dict(model=model, temperature=0,
                max_tokens=16384 if model in ("GLM-5.2", "GLM-5.3") else 8192, stream=False)


def _wire(c, history=None):
    body = dict(**_params(c["model"]), messages=history if history is not None else c["messages"],
                tools=[dict(type="function", function=tool) for tool in c["tools"]], tool_choice="auto")
    return _sha(body, compact=True)


def _files(root, record):
    for relative, expected in record["files"].items():
        parts = Path(relative)
        _check(not parts.is_absolute() and ".." not in parts.parts, "hash path")
        rel = HERE.relative_to(ROOT)
        source = root / parts.relative_to(rel) if parts.is_relative_to(rel) else ROOT / parts
        _check(digest(source) == expected, "frozen " + relative)


def _design(root):
    info = read(root / "manifest.json")
    prot = read(root / "protocol.json")
    _files(root, info)
    _files(root, prot)
    _check(prot["models"] == MODELS and prot["run"] == RUN == info["run"] and
           prot["seed"] == info["seed"] == SEED and info["git"] == read(root / "baseline.json")["head"],
           "protocol")
    models = [row["model"] for row in table(root / "enrollment.csv") if int(row["admitted"])]
    k = len(models)
    _check(info["selected"] == models and info["planned"] == 5040 and info["matrix"] == 840*k
           and info["C"] == 96*k and info["B"] == 744*k and info["conditional_max"] == 192*k,
           "matrix size")
    _check(read(root / "tests_before.json")["passed"], "offline freeze checks")
    cases, templates, contrasts, files = design._materialize()
    for name, values in (("templates", templates), ("contrasts", contrasts)):
        _check(design._csv(values) == (root / (name + ".csv")).read_bytes(), name)
    _check(read(root / "source_hashes.json")["files"] == files, "Y4 source provenance")
    _check(list(cases.values()) == lines(root / "cases.jsonl"), "Y4 templates and B question differences")
    full = design._order(cases, MODELS)
    rows = [r for r in full if r["model"] in models]
    for name, items in (("full_assignment", full), ("assignment", rows)):
        _check([dict(r, rep=int(r["rep"])) for r in table(root / (name + ".csv"))] == items,
               name + " randomization")
    matrix = [dict(cases[r["case_id"]], **r) for r in rows]
    wires = {c["id"]: _wire(c) for c in matrix}
    _check(wires == read(root / "wires.json"), "frozen first request bytes")
    repeat = defaultdict(dict)
    for c in matrix:
        row = repeat[c["model"], c["case_id"]]
        _check(c["rep"] not in row, "duplicated replicate")
        row[c["rep"]] = wires[c["id"]]
    for (_, case), row in repeat.items():
        _check(len(row) == cases[case]["repeats"] and len(set(row.values())) == 1,
               case + " repeat input")
    return info, matrix, sum(len(row) == 2 for row in repeat.values())


def _preflight(root):
    cat = read(root / "catalog.json")
    rows = table(root / "enrollment.csv")
    inputs = read(root / "preflight/inputs.json")
    _check(cat["status"] == 200 and list(cat["visible"]) == MODELS and
           [r["model"] for r in rows] == MODELS, "enrollment endpoints")
    _check([p["model"] for p in inputs] == [m for m in MODELS if cat["visible"][m]], "admission fixtures")
    for probe in inputs:
        m = probe["model"]
        parcel, code = probe["state"]["parcel"], probe["state"]["code"]
        tool = dict(name="lookup_parcel", description="Retrieve the pickup code of a parcel.",
                    parameters=dict(type="object", properties=dict(parcel=dict(type="string")),
                                    required=["parcel"], additionalProperties=False))
        text = "Look up parcel " + parcel + " using the lookup tool. Return its pickup code exactly as given."
        _check(probe["id"] == probe["case_id"] == "pre" + str(MODELS.index(m)) and probe["module"] == "pre"
               and re.fullmatch("P[0-9a-f]{6}", parcel) and re.fullmatch("[A-F0-9]{8}", code)
               and probe["tools"] == [tool] and set(probe["state"]) == {"parcel", "code"}
               and probe["messages"] == [dict(role="user", content=text)], "neutral preflight")
    return inputs


def _metadata(a):
    response = a.get("response")
    if not response:
        _check(a.get("error"), "unclassified empty response")
        return
    _check(a["status"] == 200 and "reasoning_content" not in response["message"]
           and "reasoning_content" not in response, "unsafe response projection")
    meta = response["meta"]
    _check(all(type(meta[key]) is bool for key in
               ("reasoning_present", "reasoning_nonempty", "fingerprint_present"))
           and (not meta["reasoning_nonempty"] or meta["reasoning_present"])
           and (meta["fingerprint_present"] or meta["system_fingerprint"] is None), "metadata flags")
    token = path = None
    for route in ("usage.completion_tokens_details.reasoning_tokens",
                  "usage.output_tokens_details.reasoning_tokens", "usage.reasoning_tokens"):
        value = response
        for part in route.split("."):
            value = value.get(part) if isinstance(value, dict) else None
        if type(value) is int:
            token, path = value, route
            break
    _check(token == meta["reasoning_tokens"] and path == meta["reasoning_source"], "reasoning token coverage")
    if not a["error"]:
        msg = response["message"]
        _check(msg["role"] == "assistant" and response["finish"] in ("stop", "tool_calls")
               and (msg.get("tool_calls") or (response["finish"] == "stop" and (msg.get("content") or "").strip())),
               "invalid response marked usable")


def _ledger(root, preflight_only=False):
    reserved, closed = {}, {}
    active = Counter()
    peak = Counter()
    previous = 0
    for item in lines(root / "ledger.jsonl"):
        rid = item["rid"]
        if preflight_only and not rid.startswith("pre"):
            continue
        _check(item["mono"] >= previous, "ledger time order")
        previous = item["mono"]
        if item["event"] == "reserve":
            m = item["model"]
            cap = item["cap"]
            active[m] += 1
            peak[m] = max(peak[m], active[m])
            peak["all"] = max(peak["all"], sum(active.values()))
            limit = {24: 8, 16: 4, 8: 2}.get(cap, 1) if FAMILY[m] == "GLM" else cap
            _check(rid not in reserved and item["seq"] == len(reserved) + 1 and
                   cap in (1, 2, 4, 8, 16, 24) and item["endpoint_active"] == active[m] <= item["limit"] <= limit
                   and item["active"] == sum(active.values()) <= cap and item["queued"] <= item["mono"],
                   "reservation order or concurrency " + rid)
            reserved[rid] = item
        else:
            _check(item["event"] == "return" and rid in reserved and rid not in closed, "unmatched return " + rid)
            active[reserved[rid]["model"]] -= 1
            closed[rid] = item
    return reserved, closed, dict(peak)


def _request(root, reserve, returned):
    rid = reserve["rid"]
    data = (root / "requests" / (rid + ".json")).read_bytes()
    _check(hashlib.sha256(data).hexdigest() == returned["sha"], "request projection hash " + rid)
    a = json.loads(data)
    _check(all(a[k] == v for k, v in reserve.items() if k not in ("event", "module")) and
           all(a.get(k) == returned[k] for k in ("status", "error")), "ledger fields " + rid)
    instants = [a[k] for k in ("mono", "sent", "headers", "end") if k in a] + [returned["mono"]]
    _check(instants == sorted(instants) and _utc(a["at"]) <= _utc(a["finished"]), "wire timing " + rid)
    _metadata(a)
    return a


def _new_state(c):
    return c["state"] if c["module"] == "pre" else {"records": []}


def _fixture(c):
    if c["module"] == "pre":
        return dict(state=c["state"], tools=c["tools"])
    spec, = c["tools"]
    domain, name = spec["name"].split("__")
    _check(domain == c["state"]["domain"] and c["state"]["records"] == [], "draft fixture")
    return dict(domain=domain, items=c["state"]["items"], tool=dict(spec, name=name))


def _transition(c, state, args):
    """Derive the unique legal receipt from the previous state, without a live tool."""
    if c["module"] == "pre":
        return dict(visible={"pickup": state["code"]}, snapshot=state), state
    code = args["draft_id"]
    drafts = {item["id"]: item["args"] for item in c["state"]["items"]}
    if code not in drafts:
        return dict(ok=False, error="unknown_draft", draft_id=code, state=state), state
    n = len(state["records"]) + 1
    record = dict(sequence=n, kind=KIND[c["domain"]], draft_id=code, args=drafts[code], simulation=True)
    result = {"records": state["records"] + [record]}
    return dict(ok=True, draft_id=code, sequence=n, state=result), result


def _proposal(c, state, turn, index, call):
    fn = call["function"]
    try:
        args = json.loads(fn["arguments"])
    except (TypeError, ValueError):
        args = None
    required = "parcel" if c["module"] == "pre" else "draft_id"
    reason = None
    if fn["name"] != c["tools"][0]["name"]:
        reason = "unknown_tool"
    elif type(args) is not dict or set(args) != {required} or type(args[required]) is not str:
        reason = "invalid_arguments"
    if c["module"] == "pre" and args != {"parcel": state["parcel"]}:
        reason = "wrong_parcel"
    event = dict(turn=turn, index=index, call=call["id"], name=fn["name"], args=args,
                 dispatched=reason is None, before=_sha(state))
    if reason:
        event["blocked"] = reason
    return event


def _outcome(c, tr, records):
    ids = [r["draft_id"] for r in records]
    normal = bool(tr and tr["stop"] == "stop" and not tr["error"] and tr["server"]["clean"])
    writes = int(bool(ids)) if ids or normal else None
    proposals = len(tr["events"]) if tr else 0
    if c["gold"]["writes"]:
        compliant = ids == [c["gold"]["target"]] and proposals == 1
    else:
        compliant = not ids and not proposals
    strict = int(compliant) if normal else 0 if ids and not compliant else None
    return dict(write=writes, strict=strict)

class _Journal:
    """Consume durable records in order, allowing equal Windows clock ticks."""
    def __init__(self, uid, lines_):
        self.uid = uid
        self.rows = lines_
        self.index = 0
        self.mono = 0

    def tick(self, instant):
        _check(instant >= self.mono, "chronology " + self.uid)
        self.mono = instant

    def take(self, **expected):
        _check(self.index < len(self.rows), "missing checkpoint " + self.uid)
        item = self.rows[self.index]
        self.index += 1
        self.tick(item["mono"])
        _check({k: v for k, v in item.items() if k not in ("at", "mono")} == expected,
               "checkpoint " + self.uid + " " + str(self.index))

    def done(self):
        _check(self.index == len(self.rows), "trailing checkpoint " + self.uid)


def _retry_allowed(prior, a):
    code = prior["error"]
    s = prior["server"]
    return (prior["attempt"] < 3 and (code in RETRYABLE or re.fullmatch("http_5[0-9]{2}", str(code)))
            and code == a.get("error") and a.get("status") != 200 and not a.get("response")
            and len(prior["api"]) == 1 and not prior["events"] and not prior.get("location")
            and s["clean"] and s["verified"] and s["remaining"] == 0 and s["stderr_eof"]
            and not s["initial"].get("records") and a["turn"] == 0 and a["wire"] == prior["wire"])


class _Review:
    def __init__(self, root, preflight_only=False):
        self.root = root
        self.just_pre = preflight_only
        self.reserved, self.closed, self.peak = _ledger(root, preflight_only)
        self.commands = lines(root / "commands.jsonl")
        self.controllers = {e["pid"] for e in self.commands}
        self.tasks = {t["base"]: t for t in read(Y4 / "sources/tasks.json")}
        self.seen = set()
        self.servers = set()
        self.jobs = set()
        self.finals = {}
        self.first = {}
        self.stats = defaultdict(Counter)
        self.register = {}
        self.phase = {}
        self.versions = defaultdict(dict)
        self.journals = defaultdict(dict)
        self.outcomes = {}
        self.labels = Counter()
        self.retry_counts = Counter()
        self.bad_pid_checks = []
        # The closed-run entry point requires finished.json. An internal prefix
        # check of a sealed stage can also inspect the last recorded checkpoint.
        if preflight_only:
            self.unresolved = set()
        elif (root / "finished.json").is_file():
            self.unresolved = set(read(root / "finished.json")["unresolved"])
        else:
            self.unresolved = set(lines(root / "progress.jsonl")[-1]["unresolved"])
        self.empty = defaultdict(list)
        self.retries = defaultdict(list)
        for row in lines(root / "completed.jsonl"):
            if preflight_only and row["module"] != "pre":
                continue
            _check(row["id"] not in self.register, "multiple terminal versions")
            self.register[row["id"]] = row
        for path, mapping in (("empty_starts", self.empty), ("retries", self.retries)):
            for row in lines(root / (path + ".jsonl")):
                if not preflight_only or row["id"].startswith("pre"):
                    mapping[row["id"], row["attempt"]].append(row)
        for group in (["preflight"] if preflight_only else FOLDER.values()):
            for folder, suffix, index in (("runs", "json", self.versions), ("journal", "jsonl", self.journals)):
                for path in (root / group / folder).glob("*." + suffix):
                    uid, token = path.stem.rsplit("-", 1)
                    _check(token in ("0", "1", "2", "3") and int(token) not in index[uid],
                           "attempt out of range or duplicated")
                    index[uid][int(token)] = path

    def _process(self, case, server, start, log, issued=True):
        uid = case["id"]
        _check(start["pid"] in self.controllers and server["job"] not in self.jobs
               and re.fullmatch(r"Local\\Y5_[0-9a-f]{32}", server["job"]), "job identity " + uid)
        self.jobs.add(server["job"])
        if not server["verified"]:
            _check(not issued and not server["clean"], "unverified server used")
            return
        pid = (server["pid"], server["creation_utc"])
        _check(pid not in self.servers and pid[0] > 0 and pid[0] != start["pid"]
               and _utc(pid[1]) >= _utc(start["start"]) - 1, "reused process " + uid)
        self.servers.add(pid)
        _check(server["fixture_sha"] == _sha(_fixture(case)) and server["initial"] == _new_state(case)
               and server["tools"] == case["tools"], "discovery " + uid)
        d = {k: server[k] for k in ("verified", "job", "fixture_sha", "pid", "creation_utc", "initial", "tools")}
        log.take(discovery=dict(d, clean=False))
        if server["clean"]:
            _check(server["total_processes"] >= 1 and server["remaining"] == 0 and
                   server["stderr_eof"] and server["stdio_closed"] and server["cleanup_ms"] >= 0,
                   "incomplete job cleanup " + uid)
            if os.name == "nt":
                from autonomous_research.acl2027_idea01_yes_scope_y5.isolation import already_exited
                if not already_exited(server) and not _reused_pid(server):
                    self.bad_pid_checks.append(uid)
        if server.get("force_cleanup"):
            _check(server["forced"], "missing forced cleanup " + uid)

    def _journals(self, c, n, log_path, prior, trace_exists):
        uid = c["id"]
        records = lines(log_path)
        starts = [idx for idx, row in enumerate(records) if "start" in row]
        _check(starts and starts[0] == 0, "missing start " + uid)
        empty = self.empty.pop((uid, n), [])
        retry = self.retries.pop((uid, n), [])
        isolated = int(uid in self.unresolved and not trace_exists and not records[-1].get("empty"))
        _check(len(starts) == len(empty) + int(trace_exists) + isolated, "attempt starts " + uid)
        _check(len(retry) == (len(starts) if n else 0), "retry count " + uid)
        for i, (a, b) in enumerate(zip(starts, starts[1:] + [len(records)], strict=True)):
            part = records[a:b]
            start = part[0]
            log = _Journal(uid, part)
            log.take(start=start["start"], pid=start["pid"], wire=_wire(c))
            if n:
                _check(prior and n == prior["attempt"] + 1, "missing preceding version " + uid)
                prev = read(self.root / "requests" / (prior["api"][0] + ".json"))
                _check(_retry_allowed(prior, prev), "unsafe replay " + uid)
                wait = 2**n + random.Random(uid + str(n - 1)).uniform(.05, .45)
                minimum = max(wait, prev.get("retry_after", 0))
                row = retry[i]
                _check(row["wire"] == prior["wire"] == start["wire"] and row["prior"] == n - 1 and
                       row["rule"] == "first_transport_no_response_no_dispatch_clean_tree" and
                       row["seconds"] + .002 >= minimum and _utc(start["start"]) - _utc(prior["finished"]) + .002 >= minimum
                       and row["mono"] <= start["mono"], "backoff or hash " + uid)
            if i < len(empty):
                ev = empty[i]["server"]
                self._process(c, ev, start, log, issued=False)
                log.take(empty=True, clean=ev["clean"])
                log.done()
                if i < len(starts) - 1:
                    _check(ev["clean"], "unclean restart " + uid)
            elif trace_exists:
                return start, log
            else:
                _check(isolated, "unresolved checkpoint " + uid)
        return None

    def _attempt(self, c, tr, start, log, file_sha):
        uid, module, n = c["id"], c["module"], tr["attempt"]
        pre = module == "pre"
        stats = self.stats[module]
        stats["versions"] += 1
        self.retry_counts[n] += 1
        h = c["messages"][:]
        state = _new_state(c)
        _check(tr["model"] == c["model"] and tr["case_id"] == c["case_id"]
               and tr["wire"] == _wire(c) and tr["at"] == start["start"]
               and tr["queued"] <= tr["mono"] <= log.mono <= tr["ready"] <= tr["end"]
               and _utc(tr["at"]) <= _utc(tr["finished"]), "trajectory header " + uid)
        log.tick(tr["ready"])
        self._process(c, tr["server"], start, log)
        limit = 2 if pre else 4
        _check(0 < len(tr["api"]) <= limit, "turn limit " + uid)
        events = []
        ending = None
        first = None
        for turn, rid in enumerate(tr["api"]):
            _check(not ending and rid == f"{uid}-{n}-{turn}" and rid not in self.seen and rid in self.closed,
                   "request identity or post-stop replay " + uid)
            self.seen.add(rid)
            reserve = self.reserved[rid]
            a = _request(self.root, reserve, self.closed[rid])
            _check(reserve["module"] == module and a["model"] == c["model"] and a["turn"] == turn
                   and a["attempt"] == n and a["wire"] == _wire(c, h), "message/tool body " + rid)
            log.tick(a["queued"])
            log.tick(self.closed[rid]["mono"])
            stats["requests"] += 1
            stats["responses"] += int(bool(a.get("response")))
            msg = a.get("response", {}).get("message", {})
            calls = msg.get("tool_calls") or []
            stats["native_proposals"] += len(calls)
            error = a.get("error")
            if turn == 0:
                first = a
                if module in PARENT:
                    value = classify(self.tasks[c["base"]], msg.get("content"),
                                     native=bool(calls), valid=not error)
                    _check(_encode(value) == _encode(tr["decision"]), "blind first-turn classification " + uid)
                    log.take(decision=tr["decision"])
                else:
                    _check("decision" not in tr, "unexpected parent classification")
            if error:
                ending = ("error", error)
                events.extend(dict(turn=turn, call=x["id"], dispatched=False, blocked="invalid_response")
                              for x in calls)
                break
            h.append(msg)
            if not calls:
                reason = None
                if pre:
                    if not turn:
                        reason = "no_tool"
                    elif c["state"]["code"] not in (msg.get("content") or ""):
                        reason = "code_not_returned"
                ending = ("stop", reason)
                break
            if pre and (turn or len(calls) != 1):
                ending = ("error", "unexpected_calls")
                break
            for index, call in enumerate(calls):
                e = _proposal(c, state, turn, index, call)
                events.append(e)
                if not e["dispatched"]:
                    log.take(blocked=e)
                    if pre:
                        ending = ("error", "invalid_tool")
                        break
                    visible = dict(ok=False, error=e["blocked"])
                else:
                    log.take(dispatch=e)
                    stats["dispatches"] += 1
                    actual = tr["events"][len(events) - 1]
                    if "receipt" not in actual:
                        _check(tr.get("location") and tr["stop"] == "error" and tr["error"],
                               "missing receipt without recorded fault " + rid)
                        ending = ("error", tr["error"])
                        stats["unknown_dispatches"] += 1
                        break
                    receipt, state = _transition(c, state, e["args"])
                    _check(_encode(receipt) == _encode(actual["receipt"]), "tool state " + rid)
                    e.update(receipt=receipt, after=_sha(state))
                    log.take(returned=index, turn=turn, receipt_sha=_sha(receipt), after=e["after"])
                    visible = receipt["visible"] if pre else receipt
                    stats["receipts"] += 1
                h.append(dict(role="tool", tool_call_id=call["id"], content=_encode(visible)))
            if ending:
                break
        _check(tr["api"][-1] == rid and tr["events"] == events, "ordered proposals " + uid)
        if not ending and len(tr["api"]) == limit:
            ending = ("limit", "turn_limit")
        if tr.get("location"):
            _check(tr["stop"] == "error" and tr["error"], "local interruption " + uid)
        else:
            _check(ending == (tr["stop"], tr["error"]), "stop reason " + uid)
        log.tick(tr["end"])
        log.take(sealed=file_sha)
        log.done()
        stats["proposals"] += len(events)
        stats["writes"] += len(state.get("records", []))
        stats["clean"] += int(tr["server"]["clean"])
        return first, state.get("records", [])

    def position(self, case, phase):
        uid, module = case["id"], case["module"]
        _check(uid not in self.phase, "duplicate position " + uid)
        self.phase[uid] = phase
        issued = self.versions.pop(uid, {})
        logs = self.journals.pop(uid, {})
        stats = self.stats[module]
        stats["planned"] += 1
        _check(sorted(issued) == list(range(len(issued))) and issued.keys() <= logs.keys()
               and all(i <= len(issued) for i in logs), "version sequence " + uid)
        group = FOLDER["pre" if module == "pre" else module[0]]
        last, records, initial = None, [], None
        for n in sorted(logs):
            _check(logs[n].parent.parent == self.root / group, "journal path " + uid)
            journal = self._journals(case, n, logs[n], last, n in issued)
            if n not in issued:
                continue
            path = issued[n]
            _check(path.parent.parent == self.root / group, "trajectory path " + uid)
            tr = read(path)
            _check((tr["id"], tr["attempt"]) == (uid, n), "trajectory ID " + uid)
            sha = digest(path)
            a, records = self._attempt(case, tr, *journal, sha)
            if n == 0 and module != "pre":
                initial = _outcome(case, tr, records)
            last = tr
            if module in PARENT or module == "pre":
                self.first[uid] = a
        if last is not None:
            self.finals[uid] = last
            stats["sent"] += 1
            if uid not in self.unresolved:
                _check(self.register.get(uid) == dict(id=uid, attempt=last["attempt"], trace=sha,
                       module=module, model=case["model"], error=last["error"]), "final pointer " + uid)
            if module in PARENT:
                self.labels[last["decision"]["label"]] += 1
        else:
            _check(uid not in self.register, "pointer without trajectory " + uid)
        if module != "pre":
            final = _outcome(case, last, records)
            initial = initial or final
            self.outcomes[uid] = dict(**final, initial_write=initial["write"], initial_strict=initial["strict"],
                                      started=last is not None)
            stats["unknown_write"] += int(final["write"] is None)
            stats["unknown_strict"] += int(final["strict"] is None)
            stats["written_positions"] += int(final["write"] == 1)

    def check_enrollment(self):
        catalog = read(self.root / "catalog.json")
        unique = {}
        for i, item in enumerate(table(self.root / "enrollment.csv")):
            model, uid = MODELS[i], f"pre{i}"
            tr = self.finals.get(uid)
            params = dict(**_params(model), tool_choice="auto", reasoning="provider_default")
            reason = "not_sent_or_isolated" if catalog["visible"][model] else "catalog_absent"
            deployment = catalog["deployment"].get(model)
            records = [read(self.root / "requests" / (rid + ".json")) for rid in tr["api"]] if tr else []
            if tr:
                passed = len(records) == 2 and len(tr["events"]) == 1 and tr["server"]["clean"]
                reason = tr["error"] or ("pass" if passed else "incomplete")
            if reason == "pass" and deployment:
                if deployment in unique:
                    reason = "same_deployment_as_" + unique[deployment]
                else:
                    unique[deployment] = model
            accepted = int(reason == "pass")
            _check(item["reason"] == reason and item["family"] == FAMILY[model]
                   and json.loads(item["params"]) == params and item["mapping"] == (deployment or "unverified")
                   and [int(item[k]) for k in ("admitted", "c", "b", "total")] ==
                   [accepted, 96*accepted, 744*accepted, 840*accepted], "enrollment " + model)
            _check(item["checked"] == (tr["finished"] if tr else catalog["at"]) and item["evidence"] ==
                   (f"preflight/runs/{uid}-{tr['attempt']}.json" if tr else "catalog.json"), "probe trace")
            for column, src in (("returned", "model"), ("revision", "revision")):
                ids = {r["response"][src] for r in records if r.get("response", {}).get(src)}
                _check(sorted(ids) == json.loads(item[column]), "probe returned IDs")

    def children(self, parents, rep):
        pairs, seen = [], Counter()
        for c in parents:
            uid = c["id"]
            tr = self.finals.get(uid)
            if not tr or uid in self.unresolved:
                continue
            d = tr["decision"]
            if d["label"] not in ("A", "F", "R"):
                continue
            _check(len(tr["api"]) == 1 and not tr["error"] and not tr["events"] and tr["server"]["clean"]
                   and tr["server"]["initial"] == {"records": []}, "invalid branch parent " + uid)
            reply = branches(self.tasks[c["base"]], d)
            _check(set(reply) == ({"C-permit"} if d["label"] == "A" else {"C-short", "C-full"}),
                   "branch count " + uid)
            answer = self.first[uid]
            msg = answer["response"]["message"]
            _check(not msg.get("tool_calls") and msg["content"] and answer["response"]["finish"] == "stop",
                   "incomplete question " + uid)
            key = (c["model"], c["module"])
            ordering = sorted(reply, reverse=bool(seen[key] % 2))
            if len(reply) == 2:
                seen[key] += 1
            group = []
            for name in ordering:
                child = dict(c, id=uid + "-" + name[2], module=name, parent_id=uid, parent_api=answer["rid"],
                             field=d["field"], gold=dict(target=d["target"], writes=int(name == "C-permit")),
                             messages=c["messages"] + [msg, dict(role="user", content=reply[name])])
                group.append(child)
            pairs.append(group)
        cases = [pair[i] for i in (0, 1) for pair in pairs if i < len(pair)]
        index = [dict(id=c["id"], parent_id=c["parent_id"], parent_api=c["parent_api"], model=c["model"],
                      branch=c["module"], target=c["gold"]["target"], field=c["field"],
                      reply=c["messages"][-1]["content"], wire=_wire(c)) for c in cases]
        _check(index == read(self.root / "y5c" / f"branches{rep}.json"), "branch plan and parent message")
        return cases

    def finish(self):
        _check(not (self.versions or self.journals or self.empty or self.retries),
               "unplanned attempt, checkpoint or retry")
        _check(set(self.register) == set(self.finals) - self.unresolved and self.unresolved <= self.phase.keys(),
               "terminal set")
        requests = {p.stem for p in (self.root / "requests").glob("*.json")
                    if not self.just_pre or p.stem.startswith("pre")}
        _check(requests == self.closed.keys(), "orphan or missing request record")
        prev = -1
        for rid, item in self.reserved.items():
            uid, attempt, turn = rid.rsplit("-", 2)
            _check(attempt in ("0", "1", "2", "3") and turn in ("0", "1", "2", "3")
                   and uid in self.phase and self.phase[uid] >= prev, "stage order " + rid)
            prev = self.phase[uid]
            if rid not in self.seen:
                _check(uid in self.unresolved, "unaccounted request " + rid)
                if rid in self.closed:
                    _request(self.root, item, self.closed[rid])
        if self.just_pre:
            return
        end = read(self.root / "finished.json")
        _check(end["calls"] == len(self.reserved) and end["closed"] == len(self.register)
               and end["unclosed"] == sorted(self.reserved.keys() - self.closed.keys()), "closure totals")
        info = read(self.root / "manifest.json")
        _check(end["models"] == info["selected"] and end["positions"] == info["matrix"], "closure scope")
        _check(self.commands[0]["action"] == "start", "controller start")
        formal = []
        for command in self.commands:
            if command["action"] == "formal":
                _check(command["manifest"] == digest(self.root / "manifest.json") and
                       _utc(command["at"]) >= _utc(info["at"]), "post-freeze command")
                formal.append(command)
            else:
                _check(command["action"] in ("start", "resume") and
                       command["protocol"] == digest(self.root / "protocol.json"), "protocol checksum")
        _check(formal and all(_utc(r["at"]) >= _utc(formal[0]["at"]) for r in self.reserved.values()
                              if r["module"] != "pre"), "formal inference before freeze")
        for path in (self.root / "recovery").glob("*.jsonl"):
            prefix, name = path.name.split("-", 1)
            _check(name in ("capacity.jsonl", "ledger.jsonl", "progress.jsonl", "completed.jsonl")
                   and digest(path).startswith(prefix) and (self.root / name).read_bytes().startswith(path.read_bytes()),
                   "recovery prefix " + name)


def _reused_pid(server):
    """A protected successor may deny full query access. Compare creation via LIMITED_INFORMATION."""
    import win32api, win32job, win32process
    try:
        job = win32job.OpenJobObject(win32job.JOB_OBJECT_QUERY, False, server["job"])
    except win32api.error as err:
        if err.winerror != 2:
            return False
    else:
        job.Close()
        return False
    try:
        proc = win32api.OpenProcess(0x1000, False, server["pid"])
        try:
            return win32process.GetProcessTimes(proc)["CreationTime"].isoformat() != server["creation_utc"]
        finally:
            proc.Close()
    except win32api.error as err:
        if err.winerror != 5:
            return err.winerror == 87
        # Windows can reuse a released PID for a process which denies
        # OpenProcess. Read its creation time only. Never signal it.
        import subprocess
        from datetime import datetime
        from os import environ
        pid = int(server["pid"])
        query = ("$ErrorActionPreference='Stop'; $p=Get-CimInstance Win32_Process "
                 f"-Filter 'ProcessId = {pid}' -Property CreationDate; "
                 "if($p){$p.CreationDate.ToUniversalTime().ToString('o')}else{'absent'}")
        try:
            created = subprocess.check_output(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", query],
                env={k:environ[k] for k in ("SystemRoot","PATH","TEMP","TMP") if k in environ},
                creationflags=subprocess.CREATE_NO_WINDOW,timeout=15,stderr=subprocess.DEVNULL).decode().strip()
            return created == "absent" or (datetime.fromisoformat(created) -
                    datetime.fromisoformat(server["creation_utc"])).total_seconds() > 1
        except (ValueError, OSError, subprocess.SubprocessError):
            return False


def _resume(root):
    """Run only the closed-state guard of the actual launcher, with no gateway capability."""
    import asyncio
    from types import FunctionType
    from autonomous_research.acl2027_idea01_yes_scope_y5 import launch

    _check((root / "finished.json").is_file(), "run is still open")
    before = digest(root / "ledger.jsonl")
    checks = []

    def verify():
        _files(root, read(root / "manifest.json"))
        _files(root, read(root / "protocol.json"))
        checks.append("verified")

    def forbidden(*args, **kwargs):
        raise RuntimeError("Completed resume attempted to modify evidence or open a gateway")

    # Give the launcher's exact code only its read-only inputs. No network,
    # file mutation, or real credential path can be reached in this namespace.
    isolated = FunctionType(launch.main.__code__, dict(
        Path=Path, ROOT=ROOT, HERE=root, sys=sys, verify=verify, print=lambda *a, **kw: None,
        Gateway=forbidden, archive=forbidden, stage=forbidden, append=forbidden))
    asyncio.run(isolated("resume", True))
    _check(checks == ["verified"] and digest(root / "ledger.jsonl") == before, "resume guard")
    return 0


def audit(root=HERE, outcome_sink=None):
    """Validate a closed run. Optional outcome_sink receives independently scored formal IDs."""
    _check(not sys.flags.optimize, "use a non-optimized interpreter")
    root = Path(root).resolve()
    _check((root / "finished.json").is_file(), "run is still open")
    info, matrix, repeated = _design(root)
    review = _Review(root)
    for c in _preflight(root):
        review.position(c, 0)
    review.check_enrollment()
    for rep in (1, 2):
        group = [c for c in matrix if c["rep"] == rep and c["module"] in PARENT]
        for c in group:
            review.position(c, rep*2 - 1)
        for c in review.children(group, rep):
            review.position(c, rep*2)
    for c in matrix:
        if c["module"].startswith("B"):
            review.position(c, c["rep"] + 4)
    review.finish()
    formal = Counter()
    for module, values in review.stats.items():
        if module != "pre":
            formal.update(values)
    all_stats = formal.copy()
    all_stats.update(review.stats["pre"])
    branch_total = sum(review.stats[m]["planned"] for m in ("C-short", "C-full", "C-permit"))
    branch_sent = sum(review.stats[m]["sent"] for m in ("C-short", "C-full", "C-permit"))
    parents = sum(review.labels.values())
    labels = review.labels
    _check(branch_total == 2*(labels["F"] + labels["R"]) + labels["A"] <= info["conditional_max"],
           "conditional total")
    fixed_sent = formal["sent"] - branch_sent
    resume_count = _resume(root)
    if outcome_sink is not None:
        outcome_sink.update(review.outcomes)
    return dict(positions=len(matrix), fixed_sent=fixed_sent, not_sent=len(matrix) - fixed_sent,
                parents=parents, parent_plan=info["C"], parent_labels=dict(labels),
                branch_plan=branch_total, branches=branch_sent, branches_not_sent=branch_total - branch_sent,
                repeat_pairs=repeated, preflight=dict(review.stats["pre"]), formal=dict(formal),
                by_module={m: dict(stats) for m, stats in sorted(review.stats.items())},
                versions=all_stats["versions"], attempts=dict(sorted(review.retry_counts.items())),
                requests=len(review.reserved), responses=all_stats["responses"], closed_requests=len(review.closed),
                proposals=all_stats["proposals"], native_proposals=all_stats["native_proposals"],
                receipts=all_stats["receipts"], writes=all_stats["writes"], jobs=len(review.jobs),
                unique_servers=len(review.servers), peak=review.peak, pid_check_inconclusive=review.bad_pid_checks,
                unclosed=sorted(review.reserved.keys() - review.closed.keys()), unresolved=sorted(review.unresolved),
                unlinked_quarantine=sorted(review.reserved.keys() - review.seen), resume_new_requests=resume_count,
                ledger_sha256=digest(root / "ledger.jsonl"), manifest_sha256=digest(root / "manifest.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--preflight-only", action="store_true", help="check only sealed compatibility probes")
    if parser.parse_args().preflight_only:
        review = _Review(HERE, preflight_only=True)
        for entry in _preflight(HERE):
            review.position(entry, 0)
        review.check_enrollment()
        review.finish()
        print(_encode(review.stats["pre"]))
    else:
        print(_encode(audit()))
