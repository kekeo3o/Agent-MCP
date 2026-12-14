"""Verify two official stdio servers with a fresh, isolated filesystem root."""
import asyncio
import json
import os
import sys
import tempfile
from contextlib import AsyncExitStack
from datetime import datetime, timezone
from pathlib import Path

from mcpuniverse.mcp.manager import MCPManager


ROOT = Path(__file__).resolve().parents[1]


async def main():
    # Upstream copies the parent's environment into each stdio subprocess.
    # This stand-alone probe uses no model or business credentials.
    node = ROOT / "runtime/node" / ("node.exe" if os.name == "nt" else "bin/node")
    if not node.is_file():
        raise RuntimeError("Install the project Node runtime before running this test.")
    keep = {"PATH", "SYSTEMROOT", "COMSPEC", "PATHEXT", "TEMP", "TMP", "TMPDIR",
            "WINDIR", "LANG", "LC_ALL", "USERPROFILE", "HOME", "LOCALAPPDATA", "APPDATA"}
    for key in list(os.environ):
        if key.upper() not in keep:
            del os.environ[key]
    os.environ["PYTHONUTF8"] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    runs = ROOT / "runtime/server-smoke"
    runs.mkdir(exist_ok=True, parents=True)
    sandbox = Path(tempfile.mkdtemp(prefix="trial-", dir=runs))
    input_file = sandbox / "expression.txt"
    output_file = sandbox / "result.txt"
    input_file.write_text("(6 + 8) * 3", encoding="utf-8")
    entry = ROOT / "runtime/filesystem/node_modules/@modelcontextprotocol/server-filesystem/dist/index.js"
    manager = MCPManager(config={
        "filesystem": {"stdio": {"command": str(node), "args": [str(entry), str(sandbox)]}},
        "calculator": {"stdio": {"command": sys.executable, "args": ["-m", "mcp_server_calculator"]}},
    })
    trace = {
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "kind": "scripted_real_stdio_without_model",
        "sandbox": str(sandbox), "tool_schemas": {}, "calls": [], "passed": False,
    }

    async def call(client, server, tool, args):
        reply = await client.execute_tool(tool, args)
        trace["calls"].append({"server": server, "tool": tool, "arguments": args,
                               "result": reply.model_dump(mode="json")})
        if reply.isError:
            raise RuntimeError(f"{server}.{tool} returned isError")
        return reply.content[0].text

    try:
        async with AsyncExitStack() as cleanup:
            filesystem = await manager.build_client("filesystem")
            cleanup.push_async_callback(filesystem.cleanup)
            calculator = await manager.build_client("calculator")
            cleanup.push_async_callback(calculator.cleanup)
            for name, client in (("filesystem", filesystem), ("calculator", calculator)):
                trace["tool_schemas"][name] = [t.model_dump(mode="json") for t in await client.list_tools()]
            expression = await call(filesystem, "filesystem", "read_text_file", {"path": str(input_file)})
            result = await call(calculator, "calculator", "calculate", {"expression": expression})
            await call(filesystem, "filesystem", "write_file", {"path": str(output_file), "content": result})
            restored = await call(filesystem, "filesystem", "read_text_file", {"path": str(output_file)})
            assert restored == output_file.read_text(encoding="utf-8") == "42"
        trace["passed"] = True
    except Exception as exc:
        trace["error"] = type(exc).__name__ + ": " + str(exc)
        raise
    finally:
        trace["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        evidence = ROOT / "logs" / (sandbox.name + "-servers.json")
        evidence.parent.mkdir(exist_ok=True)
        evidence.write_text(json.dumps(trace, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({"passed": trace["passed"], "trace": str(evidence.relative_to(ROOT))}))


if __name__ == "__main__":
    asyncio.run(main())
