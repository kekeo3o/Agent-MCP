"""Offline contract checks for the Phase 3 AllTools replay."""

import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("mcp", reason="PCL runtime tests use the parent workspace's pinned MCP environment")
pytest.importorskip("openai", reason="PCL runtime tests require the OpenAI SDK")
import httpx
from mcp.types import CallToolResult, TextContent, Tool

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import phase3_pcl_alltools as runner
import phase3_pcl_reference as reference
from phase3_pcl_api import make_client
from phase3_remote_agent_native_v3 import SYSTEM


def read_lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_archived_first_turns_reproduce_prompt_menu_and_token_budget():
    refs = reference.references()
    assert len(refs) == 10
    assert len({row["trial_id"] for row in refs.values()}) == 10
    budget = reference.ContextBudget()
    for row in refs.values():
        messages, count, dropped = budget.fit(row, [])
        assert messages == row["messages"]
        assert messages[0] == {"role": "system", "content": SYSTEM}
        assert messages[1]["content"].endswith("\nAllowed filesystem root: " + row["virtual_root"])
        assert row["tools"][-1]["function"]["name"] == "controller__retrieve_tools"
        assert count == row["tokens"] and dropped == 0
    row = next(iter(refs.values()))
    short = [{"role": "assistant", "content": "done"}]
    large = [{"role": "assistant", "content": " token" * reference.BUDGET["context_length"]}]
    messages, count, dropped = budget.fit(row, [large, short])
    assert messages == row["messages"] + short and dropped == 1
    assert count + reference.BUDGET["max_output_tokens"] <= reference.BUDGET["context_length"]


def test_virtual_paths_keep_prompt_and_observation_on_archived_mount(tmp_path):
    virtual = "/archive/task/sandbox"
    original = {"paths": [virtual + "/item.txt"], "content": "unchanged"}
    got = reference.translate_paths(original, virtual, tmp_path)
    assert got["paths"] == [str(tmp_path / "item.txt")]
    assert original["paths"] == [virtual + "/item.txt"]
    assert reference.model_observation("read " + got["paths"][0], tmp_path, virtual) == "read " + virtual + "/item.txt"
    with pytest.raises(ValueError):
        reference.translate_paths({"path": "/elsewhere/item.txt"}, virtual, tmp_path)
    with pytest.raises(ValueError):
        reference.translate_paths({"source": virtual, "destination": virtual + "/new"}, virtual, tmp_path)


def test_run_turns_distinguishes_format_decision_execution_and_budget(monkeypatch, tmp_path):
    monkeypatch.setenv("PCL_API_KEY", "offline-credential-fixture")
    monkeypatch.setattr(runner, "BUDGET", {**reference.BUDGET, "max_calls": 1, "max_turns": 3})
    assert "PCL_API_KEY" not in runner.child_environment()
    model = "GLM-5.3"
    virtual = "/archived/task"
    schema = {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}
    tool = Tool(name="read_file", description="Read a fixture file", inputSchema=schema)
    name = "filesystem__read_file"
    ref = {
        "messages": [{"role": "user", "content": "Read the fixture."}],
        "tools": [
            {"type": "function", "function": {"name": name, "description": tool.description, "parameters": schema}},
            {"type": "function", "function": {"name": "controller__retrieve_tools", "parameters": {"type": "object"}}},
        ],
        "virtual_root": virtual,
    }
    dispatched = []

    class Session:
        async def list_tools(self):
            return SimpleNamespace(tools=[tool])

        async def call_tool(self, name, arguments):
            dispatched.append((name, arguments))
            return CallToolResult(content=[TextContent(type="text", text="Missing fixture")], isError=True)

    def action(call_id, tool_name, arguments):
        return {"id": call_id, "type": "function", "function": {"name": tool_name, "arguments": arguments}}

    args = json.dumps({"path": virtual + "/item.txt"})
    batches = [
        [action("bad-format", name, "invalid JSON")],
        [action("decision", "unknown_tool", "{}"), action("failed", name, args)],
        [action("over-budget", name, args)],
    ]
    requests = []

    def reply(request):
        requests.append(json.loads(request.content))
        message = {"role": "assistant", "content": None, "tool_calls": batches.pop(0)}
        return httpx.Response(200, json={"model": "glm-53", "choices": [{"message": message, "finish_reason": "tool_calls"}],
                                         "usage": {"prompt_tokens": 9, "completion_tokens": 3, "total_tokens": 12}})

    def fit(reference, groups):
        return reference["messages"] + [message for group in groups for message in group], 50, 0

    row = {"tool_calls": 0, "model_generations": 0, "invalid_model_actions": 0, "reretrievals": 0,
           "decision_errors": [], "failed_tool_calls": 0, "repeated_exact_calls": 0}

    async def go():
        async with make_client(transport=httpx.MockTransport(reply)) as client:
            return await runner.run_turns(Session(), client, model, ref, SimpleNamespace(fit=fit), tmp_path, tmp_path, row)

    assert asyncio.run(go()) == "tool_call_limit"
    assert len(requests) == 3 and not batches
    assert all(req["model"] == model and req["tools"] == ref["tools"] for req in requests)
    assert [m["tool_call_id"] for m in requests[2]["messages"] if m["role"] == "tool"] == ["decision", "failed"]
    assert dispatched == [("read_file", {"path": str(tmp_path / "item.txt")})]
    assert row["tool_calls"] == row["failed_tool_calls"] == row["invalid_model_actions"] == 1
    assert [e["reason"] for e in row["decision_errors"]] == ["tool_not_in_menu"]
    assert [e["event"] for e in read_lines(tmp_path / "actions.jsonl")] == [
        "tool_format_error", "decision_error", "tool_execution_error", "budget"
    ]
    runner.account(tmp_path, row)
    assert row["total_tokens"] == 36 and row["api_attempt_errors"] == 0


@pytest.mark.parametrize(("official", "retry_errors"), [(True, True), (False, True), (None, False)])
def test_existing_outcome_resume_skips_requests(tmp_path, official, retry_errors):
    model = "GLM-5.3"
    trial = tmp_path / "out" / model / "ref"
    trial.mkdir(parents=True)
    stored = {"official_task_success": official, "attempt": 1}
    (trial / "result.json").write_text(json.dumps(stored), encoding="utf-8")
    result = asyncio.run(runner.one_trial(tmp_path / "category" / "task", model, {"trial_id": "ref"},
                                          tmp_path / "out", None, None, None, retry_errors))
    assert result == stored
    assert sorted(p.name for p in trial.iterdir()) == ["result.json"]
