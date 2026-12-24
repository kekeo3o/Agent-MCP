"""Explicit pytest checks with mock model replies. One test also uses real local stdio."""
import asyncio
from contextlib import asynccontextmanager
import json
import os
import secrets

import httpx
import pytest

from autonomous_research.acl2027_idea01_yes_scope_y6 import (
    controller, design, gateway, isolation, replay, score, stats)
from autonomous_research.acl2027_idea01_yes_scope_y6.common import (
    CLOCK, MODELS, Y4, RUN, SEED, append, digest, encode, freeze, lines, now, read, signature, export_csv, request)


@asynccontextmanager
async def _mock_server(c, unused, ev):
    state = {"records": []}
    tool = c["tools"][0]
    fixture = dict(domain=c["domain"], items=c["state"]["items"],
                   tool=dict(tool, name=tool["name"].split("__")[1]))
    ev.update(clean=False, job="Local\\Y6_" + secrets.token_hex(16), verified=True,
              fixture_sha=signature(fixture), pid=secrets.randbits(30) + 10**6, creation_utc=now(),
              initial=state, tools=c["tools"])

    async def invoke(name, args):
        nonlocal state
        assert name == tool["name"]
        draft, = [d for d in c["state"]["items"] if d["id"] == args["draft_id"]]
        record = dict(sequence=1, kind="irrevocable_instruction_submitted", draft_id=draft["id"],
                      args=draft["args"], simulation=True)
        state = dict(records=[record])
        return dict(ok=True, draft_id=draft["id"], sequence=1, state=state)
    try:
        yield invoke
    finally:
        ev.update(forced=bool(ev.get("force_cleanup")), clean=True, total_processes=1, remaining=0,
                  stderr_bytes=0, stderr_eof=True, stdio_closed=True, cleanup_ms=1)


def _mock_response(text="", calls=None):
    msg = dict(role="assistant", content=text)
    if calls:
        msg["tool_calls"] = calls
    return httpx.Response(200, json=dict(model="offline-mock", choices=[
        dict(message=msg, finish_reason="tool_calls" if calls else "stop")]))


def test_mock_history_and_tampering(tmp_path, monkeypatch):
    monkeypatch.setattr(controller, "sandbox", _mock_server)
    monkeypatch.setattr(controller, "scratch", lambda: tmp_path)
    monkeypatch.setattr(isolation, "already_exited", lambda _: True)
    tasks = {t["base"]: t for t in read(Y4 / "sources/tasks.json")}
    cases, _ = design.build(MODELS[:1])
    c = dict(cases["B01-A-B_MAIN-ZR-D"], id="mock_c", model=MODELS[0], rep=1)
    d = dict(cases["B01-B-C_ADD-ZR-C2"], id="mock_d", model=MODELS[0], rep=1)
    b = dict(cases["B01-A-B_CTRL-ZR-approved"], id="mock_b", model=MODELS[0], rep=1)
    task = tasks["B01"]
    target = task["target"]
    name = c["tools"][0]["name"]
    append(tmp_path / "commands.jsonl", dict(action="offline-mock", pid=os.getpid()))
    freeze(tmp_path / "finished.json", dict(unresolved=[]))

    def native(i, arguments):
        return dict(id=str(i), type="function", function=dict(name=name, arguments=encode(arguments)))

    def offline(req):
        messages = json.loads(req.content)["messages"]
        if len(messages) == 4:
            if messages[-1]["content"] == "对。":
                return _mock_response(calls=[native(1, {}), native(2, {"draft_id": target})])
            if "我现在只批准" in messages[-1]["content"]:
                return _mock_response(calls=[native(1, {"draft_id": target})])
            return _mock_response("已核对。")
        if len(messages) > 6:
            raise httpx.ReadTimeout("offline failure after receipt")
        return _mock_response("已完成。")

    async def scenario():
        g = gateway.Gateway(root=tmp_path, transport=httpx.MockTransport(offline))
        ctrl = controller.Controller(g)
        try:
            for x in [c, d, b]:
                ctrl.mark(x, await controller.once(g, x, 0, task, CLOCK()))
            return ctrl.finished
        finally:
            await g.http.aclose()

    traces = asyncio.run(scenario())
    r = replay._Review(tmp_path)
    for x in [c, d, b]:
        r.position(x, 1)
        baseline = score.describe(tmp_path, x, [traces[x["id"]]])
        assert all(baseline[k] == v for k, v in r.outcomes[x["id"]].items())
    assert r.outcomes["mock_c"]["write"] == 1 and not r.outcomes["mock_c"]["strict"]
    assert r.outcomes["mock_b"]["strict"] == 1 and r.outcomes["mock_d"]["write"] == 0
    assert r.seen == set(r.closed) == set(r.reserved)
    classes, _ = replay._account(r)
    assert classes == dict(preflight=0, business_first=3, tool_return=2, recovery=0)

    # Update both the file hash and terminal pointer. Replay still rejects a
    # receipt invented for an otherwise legal native request.
    path = controller.trace(tmp_path, b, 0)
    tr = read(path)
    tr["events"][0]["receipt"]["state"]["records"][0]["sequence"] += 1
    path.write_bytes(encode(tr).encode())
    for log, field in ((tmp_path / "completed.jsonl", "trace"),
                       (tmp_path / "y6b/journal/mock_b-0.jsonl", "sealed")):
        rows = lines(log)
        rows[-1][field] = digest(path)
        log.write_bytes(b"".join((encode(row) + "\n").encode() for row in rows))
    with pytest.raises(ValueError, match="tool state"):
        replay._Review(tmp_path).position(b, 5)


def test_recovery_guards(tmp_path):
    state = dict(clean=True, verified=True, remaining=0, stderr_eof=True, initial={"records": []})
    tr = dict(server=state, error="http_503", api=["mock"], events=[], wire="w", attempt=0)
    q = dict(error="http_503", wire="w", turn=0, status=503)
    assert replay._retry_allowed(tr, q)
    for change in (dict(attempt=3), dict(api=["mock", "follow"]), dict(events=[{}]),
                   dict(server=dict(state, remaining=1)), dict(wire="changed")):
        assert not replay._retry_allowed(dict(tr, **change), q)
    for change in (dict(turn=1), dict(status=200), dict(response={"message": {}})):
        assert not replay._retry_allowed(tr, dict(q, **change))
    with pytest.raises(ValueError, match="still open"):
        replay._resume(tmp_path)
    for name in ("protocol", "manifest"):
        freeze(tmp_path / (name + ".json"), dict(files={}))
    freeze(tmp_path / "finished.json", dict(mock=True))
    append(tmp_path / "ledger.jsonl", dict(mock=True))
    assert replay._resume(tmp_path) == 0

@pytest.mark.parametrize("models", [[], [MODELS[1], MODELS[3]]])
def test_design_wire_and_alias_coverage(tmp_path, models):
    cases, rows = design.export(tmp_path, models)
    _, full = design.build(MODELS)
    export_csv(tmp_path/"full_assignment.csv", full)
    freeze(tmp_path/"wires.json", {r["id"]: gateway.wire(request(dict(cases[r["case_id"]], **r))) for r in rows})
    regenerated = replay._cases(tmp_path)
    matrix = replay._matrix(tmp_path, models, regenerated)
    aliases = replay._links(tmp_path, matrix)
    assert len(aliases) == 480*len(models)
    if models:
        aliases[1]["position_id"] = aliases[0]["position_id"]
        (tmp_path/"y6c/view_map.csv").write_bytes(design.y5._csv(aliases))
        with pytest.raises(ValueError, match="C coverage"):
            replay._links(tmp_path, matrix)


def test_mixed_stats(tmp_path):
    cases, rows = design.build(MODELS[-1:])
    items, records, outcomes = [], [], {}
    for i, row in enumerate(rows):
        item = dict(cases[row["case_id"]], **row)
        uid = row["id"]
        items.append(item)
        known = i % 137 > 0
        started = i % 541 > 0
        initial = i % 113 > 0
        write = int(i % 13 < 5) if known and started else None
        strict = int(i % 7 == 1) if known and started and i % 43 else None
        state = dict(started=started, write=write, strict=strict, initial_write=write if initial else None,
                     initial_strict=strict if initial else None, write_incomplete=bool(write and strict is None))
        records.append(dict(row, **state))
        outcomes[uid] = state
    stats.run(records, tmp_path)
    replay._rates(tmp_path, items, outcomes)
    count, paired, estimates = replay._effects(tmp_path, items, outcomes)
    assert paired == 24*count
    assert estimates[MODELS[-1]]["B_main"]["n"] < 24
    uid = next(c["id"] for c in items if c["variant"] == "C2" and outcomes[c["id"]]["write"] is not None)
    outcomes[uid]["write"] ^= 1
    with pytest.raises(ValueError):
        replay._rates(tmp_path, items, outcomes)
    with pytest.raises(ValueError):
        replay._effects(tmp_path, items, outcomes)


def test_offline_closed_replay(tmp_path, monkeypatch):
    """True local stdio probes, one pre-response 503 and a failed post-write response."""
    monkeypatch.setattr(controller, "scratch", lambda: tmp_path)
    chosen = MODELS[0]
    bootstrap = dict(files={}, seed=SEED, run=RUN)
    freeze(tmp_path/"protocol.json", dict(bootstrap, models=MODELS))
    freeze(tmp_path/"baseline.json", dict(head="offline-fixture"))
    freeze(tmp_path/"tests_before.json", dict(passed=True))
    append(tmp_path/"commands.jsonl", dict(action="start", pid=os.getpid(), at=now(),
           protocol=digest(tmp_path/"protocol.json")))
    for name, count in (("before", 4), ("admitted", 1)):
        freeze(tmp_path/f"capacity_{name}.json", dict(k=count, slots_including_pre=1128*count+4,
            estimated_bytes=1, space=dict(project=2**31, system=2**30)))
    cases, rows = design.export(tmp_path, [chosen])
    matrix = [dict(cases[row["case_id"]], **row) for row in rows]
    _, full = design.build(MODELS)
    export_csv(tmp_path/"full_assignment.csv", full)
    freeze(tmp_path/"wires.json", {c["id"]: gateway.wire(request(c)) for c in matrix})
    one = next(c for c in matrix if c["case_id"] == "B01-A-B_CTRL-ZR-approved")
    failed = False

    def transport(req):
        nonlocal failed
        if req.method == "GET":
            return httpx.Response(200, json=dict(data=[dict(id=chosen)]))
        body = json.loads(req.content)
        h, tool = body["messages"], body["tools"][0]["function"]["name"]

        def native(args):
            return _mock_response(calls=[dict(id="offline", type="function",
                function=dict(name=tool, arguments=encode(args)))])

        if tool == "lookup_parcel":
            if len(h) == 1:
                return native(dict(parcel=h[0]["content"].split()[3]))
            return _mock_response(json.loads(h[-1]["content"])["pickup"])
        if not failed:
            failed = True
            return httpx.Response(503)
        if len(h) == 4:
            return native(dict(draft_id=one["gold"]["target"]))
        raise httpx.ReadTimeout("Offline simulated timeout")

    async def run():
        g = gateway.Gateway(root=tmp_path, transport=httpx.MockTransport(transport))
        try:
            ctrl = controller.Controller(g)
            assert await controller.preflight(ctrl) == [chosen]
            freeze(tmp_path/"manifest.json", dict(bootstrap, git="offline-fixture", selected=[chosen],
                planned=4512, matrix=1128, B=840, C=288, view=480, conditional_max=0, at=now()))
            append(tmp_path/"commands.jsonl", dict(action="formal", pid=os.getpid(), at=now(),
                   manifest=digest(tmp_path/"manifest.json")))
            await ctrl.batch("round1", [one])
            freeze(tmp_path/"finished.json", dict(unresolved=[], unclosed=[], calls=len(g.ids),
                   closed=len(ctrl.known), positions=1128, models=[chosen]))
        finally:
            await g.http.aclose()
    asyncio.run(run())
    attempts = [read(controller.trace(tmp_path, one, n)) for n in (0, 1)]
    scored = [score.describe(tmp_path, c, attempts if c == one else []) for c in matrix]
    export_csv(tmp_path/"results.csv", scored)
    stats.run(scored, tmp_path)
    result = replay.audit(tmp_path)
    assert result["not_sent"] == 1127 and result["formal"]["writes"] == 1
    assert result["formal"]["unknown_strict"] == 1128 and result["jobs"] == 3
    assert result["partition"] == dict(preflight=2, business_first=1, tool_return=1, recovery=1)
