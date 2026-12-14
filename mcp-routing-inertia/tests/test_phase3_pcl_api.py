"""Offline transport and protocol checks for the PCL filesystem backend."""

import asyncio
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("openai", reason="PCL tests use the parent workspace's pinned API environment")
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import phase3_pcl_api as pcl


MODEL = "DeepSeek-V4-Pro"
PAYLOAD = {"model": MODEL, "messages": [{"role": "user", "content": "Fixture task."}],
           "temperature": 0, "seed": 17, "max_tokens": 96}
CALL = {"id": "provider-id", "type": "function",
        "function": {"name": "filesystem__read_file", "arguments": '{"path":"some.txt"}'}}


def completion(*, calls=None, model="dsv4-pro", text=None):
    message = {"role": "assistant", "content": text}
    if calls is not None:
        message["tool_calls"] = calls
        message["reasoning_content"] = "offline-extension"
    return {"model": model, "choices": [{"message": message, "finish_reason": "tool_calls" if calls else "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14}}


def run_transport(monkeypatch, log, responses, **kwargs):
    monkeypatch.setenv("PCL_API_KEY", "offline-token-for-fixtures")
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        assert str(request.url) == pcl.BASE_URL + "/chat/completions"
        assert request.headers["Authorization"] == "Bearer offline-token-for-fixtures"
        assert requests[-1] == PAYLOAD
        return responses.pop(0)

    async def run():
        async with pcl.make_client(transport=httpx.MockTransport(handler)) as client:
            return await pcl.request_completion(client, PAYLOAD, log, 2, backoff=0, **kwargs)

    return asyncio.run(run())


def test_transient_retry_keeps_model_request_and_records_each_attempt(monkeypatch, tmp_path):
    log = tmp_path / "wire.jsonl"
    responses = [
        httpx.Response(429, json={"error": {"message": "offline-token-for-fixtures"}}),
        httpx.Response(200, json=completion(calls=[CALL])),
    ]
    raw = run_transport(monkeypatch, log, responses)
    assert not responses
    assistant, actions = pcl.parse_completion(raw)
    assert assistant == raw["choices"][0]["message"]
    assert actions == [{"id": "provider-id", "name": "filesystem__read_file", "arguments": {"path": "some.txt"}}]
    text = log.read_text(encoding="utf-8")
    assert "offline-token-for-fixtures" not in text
    events = [json.loads(line) for line in text.splitlines()]
    assert [e["event"] for e in events] == ["request", "response", "request", "response"]
    assert [e["attempt"] for e in events] == [1, 1, 2, 2]
    assert [events[i]["http_status"] for i in (1, 3)] == [429, 200]
    assert events[-1]["usage"]["total_tokens"] == 14
    assert events[0]["payload"] == events[2]["payload"] == PAYLOAD


@pytest.mark.parametrize(("status", "body", "attempts"), [
    (401, {"error": {"message": "wrong key"}}, 1),
    (500, {"error": {"message": "upstream"}}, 3),
    (200, completion(model="glm-53", text="different upstream"), 1),
])
def test_errors_do_not_switch_model(monkeypatch, tmp_path, status, body, attempts):
    log = tmp_path / "wire.jsonl"
    responses = [httpx.Response(status, json=body) for _ in range(attempts)]
    with pytest.raises(pcl.PCLRequestError) as error:
        run_transport(monkeypatch, log, responses)
    assert not responses and error.value.status_code == status
    events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
    assert len(events) == 2 * attempts
    assert all(e["model"] == MODEL for e in events)


@pytest.mark.parametrize("bad", [
    {**CALL, "id": ""},
    CALL,
    {**CALL, "id": "other", "function": {"name": "read", "arguments": {}}},
    {**CALL, "id": "other", "function": {"name": "read", "arguments": '{"a":1,"a":2}'}},
    {**CALL, "id": "other", "function": {"name": "read", "arguments": '[]'}},
])
def test_bad_second_call_rejects_entire_batch(bad):
    with pytest.raises(pcl.ToolFormatError):
        pcl.parse_completion(completion(calls=[CALL, bad]))


def test_final_content_and_schema_validation():
    assistant, calls = pcl.parse_completion(completion(text="Finished"))
    assert assistant["content"] == "Finished" and calls == []
    with pytest.raises(pcl.ToolFormatError):
        pcl.parse_completion(completion(text="<tool_call>{}</tool_call>"))
    with pytest.raises(pcl.ToolFormatError):
        pcl.validate_arguments({"path": 3}, {"type": "object", "properties": {"path": {"type": "string"}}})


def test_requires_dedicated_environment_variable(monkeypatch):
    monkeypatch.delenv("PCL_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "incorrect-source")
    with pytest.raises(ValueError, match="PCL_API_KEY"):
        pcl.make_client()
