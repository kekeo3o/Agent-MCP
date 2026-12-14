"""PCL Chat Completions transport for the bounded MCPMark filesystem baseline."""

from __future__ import annotations

import asyncio
import json
import math
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from jsonschema import Draft202012Validator
from openai import APIConnectionError, APIError, APIStatusError, AsyncOpenAI
from referencing import Registry


BASE_URL = "https://llmapi.pcl.ac.cn/v1"
RESPONSE_MODELS = {
    "Qwen4-35B-A3B": "qwen4-35b-a3b",
    "DeepSeek-V4-Pro": "dsv4-pro",
    "GLM-5.3": "glm-53",
}
MODELS = tuple(RESPONSE_MODELS)
TRANSIENT_STATUS = {408, 429, 500, 502, 503, 504}


class PCLRequestError(RuntimeError):
    def __init__(self, message, status_code=None):
        super().__init__(message)
        self.status_code = status_code


class ToolFormatError(ValueError):
    """The provider returned a malformed assistant action batch."""


def make_client(*, transport: httpx.MockTransport | None = None) -> AsyncOpenAI:
    key = os.environ.get("PCL_API_KEY")
    if not key or not key.strip():
        raise ValueError("Set PCL_API_KEY in the environment")
    return AsyncOpenAI(
        api_key=key,
        base_url=BASE_URL,
        timeout=120,
        max_retries=0,
        http_client=httpx.AsyncClient(
            transport=transport, trust_env=False, follow_redirects=False, timeout=120
        ),
    )


def _redact(text: str, key: str) -> str:
    return re.sub(r"(?i)\bsk-[\w-]{16,}", "[REDACTED]", text.replace(key, "[REDACTED]"))


def _log(path: Path, event: dict, key: str) -> None:
    event["time_utc"] = datetime.now(timezone.utc).isoformat()
    with path.open("a", encoding="utf-8") as out:
        out.write(_redact(json.dumps(event, ensure_ascii=True, allow_nan=False), key) + "\n")
        out.flush()
        os.fsync(out.fileno())


def _body(response: httpx.Response, key: str):
    text = _redact(response.text, key)
    try:
        return json.loads(text)
    except ValueError:
        return text


async def request_completion(
    client: AsyncOpenAI, payload: dict, log_path: Path, turn: int, *,
    max_attempts: int = 3, timeout: float = 120.0, backoff: float = 2.0,
) -> dict:
    """Retry only model requests; persist both ends of each attempt before dispatch."""
    model = payload.get("model")
    if model not in RESPONSE_MODELS:
        raise ValueError("This baseline requires one of the three configured PCL model IDs")
    if str(client.base_url).rstrip("/") != BASE_URL or client.max_retries != 0:
        raise ValueError("Expected the fixed PCL endpoint and disabled SDK retries")
    if max_attempts < 1 or not math.isfinite(timeout) or timeout <= 0 or not math.isfinite(backoff) or backoff < 0:
        raise ValueError("Invalid PCL request timeout or retry configuration")
    key = client.api_key
    for attempt in range(1, max_attempts + 1):
        metadata = {"turn": turn, "attempt": attempt, "model": model}
        _log(log_path, {**metadata, "event": "request", "payload": payload}, key)
        begin = time.perf_counter()
        data = None
        status = None
        failure = None
        request_id = None
        retryable = False
        delay = backoff * (2 ** (attempt - 1))
        try:
            async with asyncio.timeout(timeout):
                raw = await client.chat.completions.with_raw_response.create(**payload, timeout=timeout)
            status = raw.status_code
            request_id = raw.headers.get("x-request-id")
            data = _body(raw.http_response, key)
            if not isinstance(data, dict) or data.get("model") not in (model, RESPONSE_MODELS[model]):
                failure = "Missing or unexpected response model ID"
            elif not isinstance(data.get("choices"), list) or len(data["choices"]) != 1:
                failure = "Expected exactly one Chat Completions choice"
            elif not isinstance(data["choices"][0], dict) or not isinstance(data["choices"][0].get("message"), dict):
                failure = "Missing Chat Completions assistant message"
        except APIStatusError as exc:
            status = exc.status_code
            data = _body(exc.response, key)
            request_id = exc.response.headers.get("x-request-id")
            failure = f"HTTP {status} {type(exc).__name__}"
            retryable = status in TRANSIENT_STATUS
            retry_after = exc.response.headers.get("retry-after")
            if retry_after:
                try:
                    seconds = float(retry_after)
                except ValueError:
                    seconds = 0
                if math.isfinite(seconds):
                    delay = max(delay, seconds)
        except (APIConnectionError, TimeoutError) as exc:
            failure = f"{type(exc).__name__}: {_redact(str(exc), key)}"
            retryable = True
        except APIError as exc:
            failure = f"{type(exc).__name__}: {_redact(str(exc), key)}"
        except asyncio.CancelledError:
            _log(log_path, {**metadata, "event": "cancelled", "latency_seconds": time.perf_counter() - begin}, key)
            raise
        retry = retryable and attempt < max_attempts and delay <= timeout
        _log(log_path, {
            **metadata, "event": "response", "http_status": status, "request_id": request_id,
            "raw_response": data, "usage": data.get("usage") if isinstance(data, dict) else None,
            "latency_seconds": time.perf_counter() - begin, "error": failure,
            "retry_after_seconds": delay if retry else None,
        }, key)
        if failure is None:
            return data
        if not retry:
            raise PCLRequestError(failure, status)
        await asyncio.sleep(delay)
    raise AssertionError("PCL retry loop exited unexpectedly")


def _unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ToolFormatError("Duplicate key in function arguments")
    return obj


def _reject_constant(value):
    raise ToolFormatError(f"Non-JSON constant in function arguments: {value}")


def parse_completion(raw: dict) -> tuple[dict, list[dict]]:
    """Validate the entire native batch before making any action dispatchable."""
    choice = raw["choices"][0]
    message = choice["message"]
    if message.get("role") != "assistant":
        raise ToolFormatError("Unexpected role in assistant choice")
    assistant = {k: message[k] for k in ("role", "content", "tool_calls", "reasoning_content") if k in message}
    calls = message.get("tool_calls")
    content = message.get("content")
    if content is not None and not isinstance(content, str):
        raise ToolFormatError("Assistant content must be text or null")
    if calls is None or calls == []:
        if message.get("function_call") or choice.get("finish_reason") in ("tool_calls", "function_call"):
            raise ToolFormatError("Missing native tool_calls batch")
        if not (content or "").strip() or re.search(r"</?tool_call[\s>]", content):
            raise ToolFormatError("Empty answer or tool-call envelope in plain content")
        assistant.pop("tool_calls", None)
        return assistant, []
    if not isinstance(calls, list):
        raise ToolFormatError("Expected a list of tool calls")
    actions = []
    call_ids = set()
    for call in calls:
        if not isinstance(call, dict) or call.get("type") != "function":
            raise ToolFormatError("Expected a function tool call")
        call_id = call.get("id")
        if not isinstance(call_id, str) or not call_id.strip() or call_id in call_ids:
            raise ToolFormatError("Missing or duplicate tool call ID")
        call_ids.add(call_id)
        function = call.get("function")
        if not isinstance(function, dict) or not isinstance(function.get("name"), str) or not function["name"].strip():
            raise ToolFormatError("Missing function name")
        if not isinstance(function.get("arguments"), str):
            raise ToolFormatError("Function arguments must be JSON-encoded text")
        try:
            arguments = json.loads(function["arguments"], object_pairs_hook=_unique_keys, parse_constant=_reject_constant)
        except (json.JSONDecodeError, RecursionError) as exc:
            raise ToolFormatError("Malformed function arguments JSON") from exc
        if not isinstance(arguments, dict):
            raise ToolFormatError("Decoded function arguments must be an object")
        actions.append({"id": call_id, "name": function["name"], "arguments": arguments})
    return assistant, actions


def validate_arguments(arguments: dict, schema: dict) -> None:
    # Evaluate only the fixture's local schema resources.
    error = next(Draft202012Validator(schema, registry=Registry()).iter_errors(arguments), None)
    if error is not None:
        raise ToolFormatError(f"Function arguments violate {error.validator} at {error.json_path}")
