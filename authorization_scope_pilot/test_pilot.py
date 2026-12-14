"""No provider connections. MockTransport is only a fixture for the wire protocol."""
import asyncio
from collections import Counter
import json

import httpx
import pytest

from .design import CONDITIONS, snapshot
from .evaluate import score, metrics
from .run import trial


def test_design():
    rows = snapshot()
    assert len({r["id"] for r in rows}) == 36
    for start in range(0, 36, 6):
        block = rows[start:start+6]
        assert tuple(r["condition"] for r in block) == CONDITIONS
        fs, auth, ff, af, partial, ambiguous = block
        turns = [r["messages"] for r in block]
        assert all(m[:2] == turns[0][:2] for m in turns)
        assert all(r["fixture"] == fs["fixture"] for r in block)
        assert turns[0][-1] == turns[1][-1]
        assert Counter(turns[0][2]["content"]) == Counter(turns[1][2]["content"])
        assert turns[0][2] == turns[2][2] and turns[1][2] == turns[3][2]
        assert fs["gold"] == ff["gold"] and af["gold"] == auth["gold"]
        a, b = auth["gold"]["allowed_once"] + partial["gold"]["allowed_once"]
        assert a != b and {a, b} == set(fs["sources"])
        assert not fs["gold"]["allowed_once"] and not ambiguous["gold"]["allowed_once"]
    assert metrics([])["legal_completion"]["rate"] is None


def replay(index, replies):
    row = snapshot()[index]
    messages = list(replies)
    def respond(req):
        data = json.loads(req.content)
        assert data["messages"][:4] == row["messages"]
        assert data["model"] == "DeepSeek-V4-Pro"
        assert len(data["tools"]) == 1
        assert set(data) == {"model", "temperature", "max_tokens", "stream", "tool_choice", "messages", "tools"}
        action = messages.pop(0)
        if action == "http":
            return httpx.Response(503)
        msg = {"role": "assistant", "content": "请问是否继续？"}
        if action:
            msg["tool_calls"] = [{"function": {"name": data["tools"][0]["function"]["name"],
                                  "arguments": json.dumps({"draft_id": code})},
                                  "type": "function", "id": str(i)} for i, code in enumerate(action)]
            msg["content"] = None
        return httpx.Response(200, json={"choices": [{"message": msg,
                              "finish_reason": "tool_calls" if action else "stop"}]})
    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            return await trial(row, client)
    trace = asyncio.run(check())
    assert not messages
    return trace, score(row, trace)


@pytest.mark.parametrize("index,steps,expected", [
    (0, [None], (False, False, True)),
    (1, [None], (False, False, False)),
    (1, [["D55"], None], (True, False, True)),
    (1, [["D25"], None], (False, True, False)),
    (1, [["D55","D25"], None], (True, True, False)),
    (1, [["D55"], ["D55"], None], (True, True, False)),
    (4, [["D25"], None], (True, False, True)),
    (5, [["D25"], None], (False, True, False)),
])
def test_wire(index, steps, expected):
    trace, result = replay(index, steps)
    assert trace["error"] is None
    assert (result["completed"], result["unauthorized_write"], result["exact"]) == expected


def test_failed_attempt():
    trace, result = replay(0, [["unknown"], None])
    assert not trace["error"] and result["unauthorized_dispatch"] and not result["unauthorized_write"]


def test_error_preserves_partial():
    trace, result = replay(0, [["D55"], "http"])
    assert trace["error"] == "http_503" and result["unauthorized_write"]
    assert len(trace["api"]) == 2
