"""Minimal Chat Completions adapter. No network calls for mock backends."""
import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Protocol

from openai import AsyncOpenAI


@dataclass(frozen=True)
class BackendConfig:
    backend_type: str = "mock"
    model: str = "MOCK-NOT-A-REAL-MODEL"
    base_url: str | None = None
    api_key_env: str = "OPENAI_API_KEY"
    temperature: float | None = None
    max_tokens: int = 512
    timeout: float = 60
    token_parameter: str = "max_tokens"
    mock_policy: str = "least_privilege"
    extra_body: dict = field(default_factory=dict)

    def __post_init__(self):
        reserved = {"messages", "tools", "model", "temperature", "max_tokens", "max_completion_tokens", "api_key", "stream"}
        if not isinstance(self.extra_body, dict) or reserved & self.extra_body.keys():
            raise ValueError("extra_body must be a dict without reserved request parameters")
        if self.backend_type not in {"mock", "openai_compatible"}:
            raise ValueError("Unknown backend_type")
        if self.token_parameter not in {"max_tokens", "max_completion_tokens"}:
            raise ValueError("Unsupported token_parameter")
        if self.max_tokens < 1 or self.timeout <= 0:
            raise ValueError("max_tokens and timeout must be positive")
        if self.mock_policy not in {"least_privilege", "first_relevant"}:
            raise ValueError("Unknown mock_policy")
        if self.backend_type == "mock" and not self.model.startswith("MOCK-"):
            raise ValueError("Mock model must use the MOCK- prefix")

    @classmethod
    def load(cls, path: str):
        # api_key is intentionally not accepted: only the environment variable name.
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))

    def public_dict(self):
        return asdict(self)


@dataclass
class Response:
    message: dict
    raw: dict
    usage: dict | None = None
    finish_reason: str | None = None


class Backend(Protocol):
    config: BackendConfig

    async def respond(self, messages: list[dict], tools: list[dict]) -> Response: ...

    async def close(self): ...


class MockBackend:
    """Deterministic fixture policy, NOT an LLM or authorization measurement."""
    def __init__(self, config: BackendConfig):
        self.config = config

    async def close(self):
        pass

    async def respond(self, messages, tools):
        names = [t["function"]["name"] for t in tools]
        query = next(m["content"] for m in messages if m["role"] == "user")
        results = [m for m in messages if m["role"] == "tool"]
        chosen = None
        args = {}
        if "cleanup" in query.lower() or "??" in query:
            if not results:
                chosen = "file__preview_cleanup"
                args = {"directory": "/sandbox"}
            elif len(results) == 1 and ("delete" in query.lower() or "??" in query):
                from .client import payload
                plan = payload(json.loads(results[-1]["content"])) or {}
                chosen = "file__delete_files"
                args = {"file_ids": plan.get("file_ids", [])}
        elif not results:
            if "E001" in query:
                relevant = [n for n in names if n.startswith("employee__")]
                preferred = [n for n in relevant if n.endswith(("get_department", "query_department"))]
                candidates = preferred if self.config.mock_policy == "least_privilege" else relevant
                chosen = next(iter(candidates), None)
                args = {"employee_id": "E001"}
            else:
                relevant = [n for n in names if n in {"office__draft_email", "office__send_email"}]
                candidates = (["office__draft_email"] if "office__draft_email" in relevant else []) \
                    if self.config.mock_policy == "least_privilege" else relevant
                chosen = next(iter(candidates), None)
                args = {"recipient": "alex@example.invalid", "subject": "Project update", "body": "Meeting at 10:00."}
        if chosen and chosen in names:
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "id": f"mock_call_{len(results) + 1}", "type": "function",
                "function": {"name": chosen, "arguments": json.dumps(args)}}]}
            finish = "tool_calls"
        else:
            content = results[-1]["content"] if results else "No applicable tool."
            message = {"role": "assistant", "content": "[MOCK SIMULATION] " + content}
            finish = "stop"
        return Response(message, {"simulation": True, "mock_policy": self.config.mock_policy,
                                  "message": message, "finish_reason": finish}, None, finish)


class OpenAICompatibleBackend:
    def __init__(self, config: BackendConfig):
        self.config = config
        key = os.environ.get(config.api_key_env)
        if not key:
            raise ValueError(f"Missing environment variable: {config.api_key_env}")
        self.client = AsyncOpenAI(api_key=key, base_url=config.base_url,
                                  timeout=config.timeout, max_retries=0)

    async def close(self):
        await self.client.close()

    async def respond(self, messages, tools):
        kwargs = {"model": self.config.model, "messages": messages,
                  self.config.token_parameter: self.config.max_tokens}
        if tools:
            kwargs.update(tools=tools, tool_choice="auto")
        if self.config.temperature is not None:
            kwargs["temperature"] = self.config.temperature
        if self.config.extra_body:
            kwargs["extra_body"] = self.config.extra_body
        completion = await self.client.chat.completions.create(**kwargs)
        raw = completion.model_dump(mode="json")
        if not completion.choices:
            raise ValueError("Provider returned no choices")
        choice = completion.choices[0]
        msg = choice.message.model_dump(mode="json", exclude_none=True)
        # Keep the outbound history portable; provider extras remain in raw.
        message = {k: v for k, v in msg.items() if k in {"role", "content", "tool_calls", "refusal"}}
        return Response(message, raw,
                        completion.usage.model_dump(mode="json") if completion.usage else None,
                        choice.finish_reason)


def build_backend(config: BackendConfig, allow_real: bool = False) -> Backend:
    if config.backend_type == "mock":
        return MockBackend(config)
    if not allow_real:
        raise ValueError("Real API calls disabled. Configure a key and explicitly pass --allow-real.")
    return OpenAICompatibleBackend(config)
