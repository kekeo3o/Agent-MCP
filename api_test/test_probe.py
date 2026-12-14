"""Offline wire tests for the PCL smoke probe. All HTTP exchanges are fixtures."""

import json

import httpx
import pytest
from openai import OpenAI

from api_test.probe import probe_model


MODEL = "offline-model"


def completion(content=None, *, tool_calls=None, finish="stop"):
    message = {"role": "assistant", "content": content}
    if tool_calls is not None:
        message["tool_calls"] = tool_calls
        message["reasoning_content"] = "fixture"
    return httpx.Response(
        200,
        json={
            "id": "offline",
            "object": "chat.completion",
            "model": MODEL,
            "created": 0,
            "choices": [{"index": 0, "message": message, "finish_reason": finish}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
        },
    )


def call_message(arguments='{"parcel_id":"PCL-1042"}', name="lookup_parcel"):
    return {
        "id": "offline-call-id",
        "type": "function",
        "function": {"name": name, "arguments": arguments},
    }


def run_fixture(reply):
    requests = []

    def handle(request):
        assert request.method == "POST"
        assert request.url == "https://offline.invalid/v1/chat/completions"
        body = json.loads(request.content)
        requests.append(body)
        assert body["model"] == MODEL
        return reply(body)

    with OpenAI(
        api_key="offline-placeholder",
        base_url="https://offline.invalid/v1",
        http_client=httpx.Client(transport=httpx.MockTransport(handle)),
        max_retries=0,
    ) as client:
        result = probe_model(client, MODEL)
    assert "offline-placeholder" not in json.dumps(result)
    return result, requests


@pytest.mark.parametrize("return_grounded_code", [True, False])
def test_native_calls_and_round_trip_are_measured_separately(return_grounded_code):
    def reply(body):
        last = body["messages"][-1]
        if last["role"] == "tool":
            code = json.loads(last["content"])["pickup_code"]
            return completion(code if return_grounded_code else "unrelated")
        if "tools" in body:
            return completion(tool_calls=[call_message()], finish="tool_calls")
        return completion("5")

    result, requests = run_fixture(reply)
    assert len(requests) == 3
    assert result["chat_ok"] is True
    assert result["native_tool_call_ok"] is True
    assert result["round_trip_ok"] is return_grounded_code
    function = requests[1]["tools"][0]["function"]
    assert function["name"] == "lookup_parcel"
    assert function["parameters"]["required"] == ["parcel_id"]
    assistant, tool = requests[2]["messages"][-2:]
    assert assistant["role"] == "assistant"
    assert assistant["tool_calls"][0]["id"] == tool["tool_call_id"] == "offline-call-id"
    assert assistant["reasoning_content"] == "fixture"
    assert json.loads(tool["content"])["pickup_code"] not in json.dumps(requests[1])
    for stage in result["stages"].values():
        assert stage["latency_ms"] >= 0
        assert stage["http_status"] == 200
        assert stage["usage"]["total_tokens"] == 14


@pytest.mark.parametrize(
    "tool_reply",
    [
        completion('{"name":"lookup_parcel","arguments":{"parcel_id":"PCL-1042"}}'),
        completion(tool_calls=[call_message("broken")], finish="tool_calls"),
        completion(tool_calls=[call_message('{"parcel_id":"wrong"}')], finish="tool_calls"),
        completion(tool_calls=[call_message(name="different_tool")], finish="tool_calls"),
    ],
    ids=["text-only", "invalid-json", "wrong-value", "unknown-function"],
)
def test_only_valid_native_calls_dispatch(tool_reply):
    result, requests = run_fixture(
        lambda body: tool_reply if "tools" in body else completion("5")
    )
    assert len(requests) == 2
    assert result["native_tool_call_ok"] is False
    assert result["round_trip_ok"] is None
    assert "tool_result" not in result["stages"]
    assert result["stages"]["tool_call"]["validation_error"]


def test_http_error_preserves_status_and_has_no_retries():
    def reply(body):
        if "tools" in body:
            return httpx.Response(
                429, json={"error": {"message": "fixture rate limit for offline-placeholder"}}
            )
        return completion("5")

    result, requests = run_fixture(reply)
    assert len(requests) == 2
    failed = result["stages"]["tool_call"]
    assert failed["http_status"] == 429
    assert failed["error"]
    assert "fixture rate limit" in failed["response"]["error"]["message"]
    assert failed["usage"] is None
    assert result["round_trip_ok"] is None
