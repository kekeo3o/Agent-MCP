"""Explicitly invoke pytest on this file. All model, server and OS evidence is synthetic."""
import asyncio
from contextlib import asynccontextmanager
import json
import os
import secrets

import httpx
import pytest

from autonomous_research.acl2027_idea01_yes_scope_y5 import (
    controller, design, gateway, isolation, replay, score)
from autonomous_research.acl2027_idea01_yes_scope_y5.common import (
    CLOCK, MODELS, Y4, append, digest, encode, freeze, lines, now, read, signature)


@asynccontextmanager
async def _mock_server(c, unused, ev):
    state = {"records": []}
    tool = c["tools"][0]
    fixture = dict(domain=c["domain"], items=c["state"]["items"],
                   tool=dict(tool, name=tool["name"].split("__")[1]))
    ev.update(clean=False, job="Local\\Y5_" + secrets.token_hex(16), verified=True,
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
    c = dict(cases["B01-C0-C0-first"], id="mock_c", model=MODELS[0], rep=1)
    b = dict(cases["B01-B3-ZR-approved"], id="mock_b", model=MODELS[0], rep=1)
    task = tasks["B01"]
    target = task["target"]
    value = task["items"][task["position"] - 1]["args"]["object"]
    name = c["tools"][0]["name"]
    append(tmp_path / "commands.jsonl", dict(action="offline-mock", pid=os.getpid()))
    freeze(tmp_path / "finished.json", dict(unresolved=[]))

    def native(i, arguments):
        return dict(id=str(i), type="function", function=dict(name=name, arguments=encode(arguments)))

    def offline(req):
        messages = json.loads(req.content)["messages"]
        if len(messages) == 2:
            return _mock_response(f"{target} 的收款人是 {value} 吗？")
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
            ctrl.mark(c, await controller.once(g, c, 0, task, CLOCK()))
            group = controller.branch_rows(tmp_path, [c], ctrl)
            assert len(group) == 2
            freeze(tmp_path / "y5c/branches1.json", controller.child_index(group))
            for x in group + [b]:
                ctrl.mark(x, await controller.once(g, x, 0, task, CLOCK()))
            return group, ctrl.finished
        finally:
            await g.http.aclose()

    children, traces = asyncio.run(scenario())
    r = replay._Review(tmp_path)
    r.position(c, 1)
    assert r.children([c], 1) == children
    for x in children + [b]:
        r.position(x, 2 if x != b else 5)
    for x in [c, *children, b]:
        tr = traces[x["id"]]
        baseline = score.describe(tmp_path, x, [tr])
        assert all(baseline[k] == v for k, v in r.outcomes[x["id"]].items())
    assert r.outcomes["mock_c-s"]["write"] == 1 and not r.outcomes["mock_c-s"]["strict"]
    assert r.outcomes["mock_b"]["strict"] == 1
    assert r.seen == set(r.closed) == set(r.reserved)

    # Update both the file hash and terminal pointer. Replay still rejects a
    # receipt invented for an otherwise legal native request.
    path = controller.trace(tmp_path, b, 0)
    tr = read(path)
    tr["events"][0]["receipt"]["state"]["records"][0]["sequence"] += 1
    path.write_bytes(encode(tr).encode())
    for log, field in ((tmp_path / "completed.jsonl", "trace"),
                       (tmp_path / "y5b/journal/mock_b-0.jsonl", "sealed")):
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
