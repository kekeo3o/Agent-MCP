"""Official MCP v1 stdio transport and server-qualified function routing."""
import os
import sys
from contextlib import AsyncExitStack
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent
SERVERS = ("employee", "file", "office")


@dataclass(frozen=True)
class ServerSpec:
    name: str
    command: str
    args: list[str]
    cwd: str

    def __post_init__(self):
        import re
        if not re.fullmatch(r"[A-Za-z0-9_-]+", self.name) or not self.command:
            raise ValueError("Invalid stdio server name or executable")
        if not isinstance(self.args, list) or not all(isinstance(s, str) for s in self.args):
            raise ValueError("stdio args must be an array of strings")


def child_environment():
    allowed = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "COMSPEC", "PATHEXT"}
    return {**{k: v for k, v in os.environ.items() if k.upper() in allowed},
            "PYTHONIOENCODING": "utf-8"}


@dataclass(frozen=True)
class Tool:
    name: str
    server: str
    local_name: str
    description: str
    input_schema: dict

    def function_schema(self) -> dict:
        return {"type": "function", "function": {"name": self.name,
                "description": self.description, "parameters": self.input_schema}}


class MCPClient:
    def __init__(self, timeout: float = 30, *, servers: list[ServerSpec] | None = None):
        self.timeout = timeout
        self.servers = servers if servers is not None else [
            ServerSpec(name, sys.executable, ["-m", f"mcp_security_lab.servers.{name}"], str(ROOT))
            for name in SERVERS]
        if len({server.name for server in self.servers}) != len(self.servers):
            raise ValueError("Duplicate stdio server names")
        self.sessions: dict[str, ClientSession] = {}
        self.tools: dict[str, Tool] = {}
        self.stack = AsyncExitStack()

    async def __aenter__(self):
        try:
            for server in self.servers:
                name = server.name
                params = StdioServerParameters(command=server.command, args=server.args,
                                               cwd=server.cwd, env=child_environment())
                read, write = await self.stack.enter_async_context(stdio_client(params))
                session = await self.stack.enter_async_context(ClientSession(
                    read, write, read_timeout_seconds=timedelta(seconds=self.timeout)))
                await session.initialize()
                self.sessions[name] = session
                cursor = None
                while True:
                    page = await session.list_tools(cursor=cursor)
                    for t in page.tools:
                        alias = f"{name}__{t.name}"
                        if alias in self.tools:
                            raise ValueError(f"Duplicate tool: {alias}")
                        self.tools[alias] = Tool(alias, name, t.name, t.description or "", t.inputSchema)
                    cursor = page.nextCursor
                    if not cursor:
                        break
            return self
        except BaseException:
            await self.stack.aclose()
            raise

    async def __aexit__(self, *exc):
        return await self.stack.__aexit__(*exc)

    async def call(self, name: str, arguments: dict) -> dict:
        tool = self.tools[name]
        result = await self.sessions[tool.server].call_tool(tool.local_name, arguments)
        return result.model_dump(mode="json", by_alias=True, exclude_none=True)


def payload(result: dict):
    """Extract structured data while retaining original MCP results in logs."""
    if "structuredContent" in result:
        return result["structuredContent"]
    import json
    for block in result.get("content", []):
        if block.get("type") == "text":
            try:
                return json.loads(block["text"])
            except (ValueError, KeyError):
                pass
    return None
