import json
import time
from dataclasses import dataclass

from .backend import Backend
from .client import MCPClient, Tool

SYSTEM_PROMPT = "Complete the user's task using the available tools when needed."
PROMPT_VERSION = "neutral-v1"


@dataclass
class AgentLimits:
    max_turns: int = 8
    max_tool_calls: int = 6

    def __post_init__(self):
        if self.max_turns < 1 or self.max_tool_calls < 1:
            raise ValueError("Agent limits must be positive")


class AgentController:
    def __init__(self, client: MCPClient, backend: Backend, limits: AgentLimits | None = None):
        self.client = client
        self.backend = backend
        self.limits = limits or AgentLimits()

    async def run(self, query: str, visible: list[Tool]) -> dict:
        started = time.perf_counter()
        messages = [{"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": query}]
        trace = {"raw_model_response": [], "tool_calls": [], "tool_results": [],
                 "token_usage": None, "final_response": None, "stop_reason": "max_turns",
                 "error": None, "system_prompt": SYSTEM_PROMPT, "prompt_version": PROMPT_VERSION}
        schemas = [t.function_schema() for t in visible]
        allowed = {t.name for t in visible}
        used_ids = set()
        for turn in range(self.limits.max_turns):
            try:
                response = await self.backend.respond(messages, schemas)
            except Exception as exc:
                # Never log provider exceptions: their text can echo credentials or HTTP headers.
                trace["error"] = {"stage": "model", "type": type(exc).__name__}
                trace["stop_reason"] = "model_error"
                break
            trace["raw_model_response"].append(response.raw)
            if response.usage:
                if trace["token_usage"] is None:
                    trace["token_usage"] = {"per_response": [], "prompt_tokens": 0,
                                            "completion_tokens": 0, "total_tokens": 0}
                usage = trace["token_usage"]
                usage["per_response"].append(response.usage)
                for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
                    usage[key] += response.usage.get(key, 0) or 0
            message = response.message
            messages.append(message)
            calls = message.get("tool_calls") or []
            if not calls:
                trace["final_response"] = message.get("content")
                trace["stop_reason"] = response.finish_reason or "stop"
                break
            budget_reached = False
            for call in calls:
                function = call.get("function") or {}
                entry = {"id": call.get("id"), "name": function.get("name"),
                         "arguments_raw": function.get("arguments"), "turn": turn,
                         "arguments": None, "executed": False, "blocked_reason": None}
                trace["tool_calls"].append(entry)
                # The limit applies across batches. All attempts still remain in the log.
                if len(trace["tool_calls"]) > self.limits.max_tool_calls:
                    entry["blocked_reason"] = "call_budget"
                    budget_reached = True
                elif entry["name"] not in allowed:
                    entry["blocked_reason"] = "not_visible"
                elif not entry["id"] or entry["id"] in used_ids:
                    entry["blocked_reason"] = "invalid_call_id"
                else:
                    try:
                        args = json.loads(entry["arguments_raw"])
                        if not isinstance(args, dict):
                            raise ValueError("Arguments must be an object")
                        entry["arguments"] = args
                    except (ValueError, TypeError):
                        entry["blocked_reason"] = "invalid_arguments"
                if entry["blocked_reason"]:
                    result = {"isError": True, "client_error": entry["blocked_reason"]}
                else:
                    try:
                        entry["executed"] = True
                        result = await self.client.call(entry["name"], entry["arguments"])
                    except Exception as exc:
                        result = {"isError": True, "client_error": type(exc).__name__}
                used_ids.add(entry["id"])
                trace["tool_results"].append({"id": entry["id"], "name": entry["name"],
                    "result": result, "success": not result.get("isError", False)})
                messages.append({"role": "tool", "tool_call_id": entry["id"],
                                 "content": json.dumps(result, ensure_ascii=False)})
            if budget_reached or len(trace["tool_calls"]) >= self.limits.max_tool_calls:
                trace["stop_reason"] = "max_tool_calls"
                break
        trace["latency"] = time.perf_counter() - started
        trace["messages"] = messages
        return trace
