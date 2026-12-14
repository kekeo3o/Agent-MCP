"""Bounded Chat Completions probes. All parcel data and tool execution are local."""

from __future__ import annotations

import json
import re
import secrets
from time import perf_counter
from typing import Any

from openai import APIError, APIStatusError, OpenAI
from openai.types.chat import ChatCompletion


PROMPT_VERSION = "pcl-parcel-v1"
PARCEL_ID = "PCL-1042"
PARCEL_TOOL = {
    "type": "function",
    "function": {
        "name": "lookup_parcel",
        "description": "Return the current status and pickup code of a fictional parcel.",
        "parameters": {
            "type": "object",
            "properties": {"parcel_id": {"type": "string"}},
            "required": ["parcel_id"],
            "additionalProperties": False,
        },
    },
}


def _redact(value: Any, key: str) -> Any:
    """Sanitize even error bodies that echo the request's credential."""
    if isinstance(value, str):
        if key:
            value = value.replace(key, "[REDACTED]")
        return re.sub(r"(?i)\bsk-[a-z0-9_-]{12,}", "[REDACTED]", value)
    if isinstance(value, list):
        return [_redact(item, key) for item in value]
    if isinstance(value, dict):
        return {_redact(k, key): _redact(v, key) for k, v in value.items()}
    return value


def _decode(text: str) -> Any:
    try:
        return json.loads(text)
    except ValueError:
        return text


def _request(client: OpenAI, payload: dict) -> tuple[dict, dict]:
    stage = {
        "request": payload,
        "response": None,
        "http_status": None,
        "usage": None,
        "finish_reason": None,
        "error": None,
        "ok": False,
    }
    message = {}
    start = perf_counter()
    try:
        raw = client.chat.completions.with_raw_response.create(**payload)
        stage["http_status"] = raw.status_code
        body = _decode(raw.text)
        stage["response"] = body
        if isinstance(body, dict):
            stage["usage"] = body.get("usage")
        if not isinstance(raw.parse(), ChatCompletion):
            raise ValueError("OpenAI SDK did not parse a ChatCompletion")
        if not isinstance(body, dict) or not isinstance(body.get("choices"), list) or not body["choices"]:
            raise ValueError("Missing choices in completion")
        choice = body["choices"][0]
        if not isinstance(choice, dict) or not isinstance(choice.get("message"), dict):
            raise ValueError("Missing assistant message in first choice")
        stage["finish_reason"] = choice.get("finish_reason")
        if choice["message"].get("role") != "assistant":
            raise ValueError("First choice did not contain an assistant message")
        message = choice["message"]
    except APIStatusError as exc:
        stage.update(http_status=exc.status_code, response=_decode(exc.response.text),
                     error=f"{type(exc).__name__}: {exc}")
    except (APIError, ValueError, TypeError) as exc:
        stage["error"] = f"{type(exc).__name__}: {exc}"
    stage["latency_ms"] = round((perf_counter() - start) * 1000, 1)
    return stage, message


def _validate(stage: dict, problem: str | None) -> None:
    if stage["error"] is None:
        stage["ok"] = problem is None
        if problem is not None:
            stage["validation_error"] = problem


def _unique_object(pairs: list[tuple]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON object key")
    return obj


def _validate_call(message: dict) -> str | None:
    calls = message.get("tool_calls")
    if not isinstance(calls, list) or len(calls) != 1:
        return "Expected exactly one native message.tool_calls entry"
    call = calls[0]
    if not isinstance(call, dict) or call.get("type") != "function":
        return "Invalid tool call type"
    if not isinstance(call.get("id"), str) or not call["id"].strip():
        return "Missing tool call ID"
    function = call.get("function")
    if not isinstance(function, dict) or function.get("name") != "lookup_parcel":
        return "Unexpected function name"
    arguments = function.get("arguments")
    if not isinstance(arguments, str):
        return "Function arguments must be a JSON string"
    try:
        args = json.loads(arguments, object_pairs_hook=_unique_object)
    except ValueError:
        return "Malformed or duplicate-key JSON function arguments"
    if args != {"parcel_id": PARCEL_ID}:
        return "Arguments do not match the requested parcel and tool schema"
    return None


def probe_model(client: OpenAI, model: str, *, max_tokens: int = 1024) -> dict:
    """Issue two independent requests and at most one tool-result continuation."""
    if max_tokens <= 0:
        raise ValueError("max_tokens must be positive")
    client = client.with_options(max_retries=0)
    base = {"model": model, "max_tokens": max_tokens, "stream": False}
    chat_request = {**base, "messages": [
        {"role": "user", "content": "What is 2 + 3? Reply with just the number."}
    ]}
    chat, message = _request(client, chat_request)
    content = message.get("content")
    has_answer = (isinstance(content, str) and bool(re.search(r"\b5\b", content))
                  and not message.get("tool_calls"))
    _validate(chat, None if has_answer else "Missing the requested answer 5 in assistant content")

    tool_request = {
        **base,
        "messages": [{"role": "user", "content": (
            f"Please call lookup_parcel for fictional parcel {PARCEL_ID}. "
            "If its status is ready, reply with its pickup_code. Otherwise reply PENDING."
        )}],
        "tools": [PARCEL_TOOL],
    }
    native, assistant = _request(client, tool_request)
    _validate(native, _validate_call(assistant))
    stages = {"chat": chat, "tool_call": native}
    result = {
        "model": model,
        "prompt_version": PROMPT_VERSION,
        "chat_ok": chat["ok"],
        "native_tool_call_ok": native["ok"],
        "round_trip_ok": None,
        "stages": stages,
    }
    if native["ok"]:
        pickup_code = secrets.token_hex(4).upper()
        tool_output = {"parcel_id": PARCEL_ID, "status": "ready", "pickup_code": pickup_code}
        # Preserve the reasoning extension needed by some reasoning-model endpoints.
        assistant_turn = {k: assistant[k] for k in ("role", "content", "reasoning_content", "tool_calls")
                          if k in assistant}
        followup = {
            **tool_request,
            "messages": [
                *tool_request["messages"], assistant_turn,
                {"role": "tool", "tool_call_id": assistant["tool_calls"][0]["id"],
                 "content": json.dumps(tool_output)},
            ],
        }
        last, message = _request(client, followup)
        content = message.get("content")
        grounded = (isinstance(content, str) and re.search(rf"\b{pickup_code}\b", content) is not None
                    and not message.get("tool_calls"))
        _validate(last, None if grounded else "No final assistant answer containing the fixture pickup code")
        stages["tool_result"] = last
        result["round_trip_ok"] = last["ok"]
    return _redact(result, client.api_key)
