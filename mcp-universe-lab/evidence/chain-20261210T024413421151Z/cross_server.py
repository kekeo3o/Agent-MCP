"""Run one bounded, tool-grounded integration check with the upstream FunctionCall agent."""
import argparse
import asyncio
import hashlib
import json
import os
import re
import secrets
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic

from dotenv import dotenv_values
from mcpuniverse.agent.function_call import FunctionCall
from mcpuniverse.llm.openai import OpenAIModel
from mcpuniverse.mcp.manager import MCPManager
from mcpuniverse.tracer import Tracer

ROOT = Path(__file__).resolve().parents[1]


async def run(model_name):
    config = json.loads((ROOT / "configs/pcl.json").read_text(encoding="utf-8"))
    if config["base_url"] != "https://llmapi.pcl.ac.cn/v1":
        raise ValueError("Unexpected credential destination")
    key_path = Path(os.getenv("MCP_UNIVERSE_PCL_ENV", Path.home() / ".config/mcp-universe-pcl/.env"))
    key = os.getenv("PCL_API_KEY") or dotenv_values(key_path, interpolate=False).get("PCL_API_KEY")
    if not key:
        raise ValueError("Private PCL configuration required")
    # The upstream stdio transport copies os.environ to its subprocesses.
    allow = {"SYSTEMROOT", "WINDIR", "PATHEXT", "PATH", "COMSPEC", "TEMP", "TMP", "TMPDIR",
             "HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "LANG", "LC_ALL", "SYSTEMDRIVE"}
    for name in list(os.environ):
        if name.upper() not in allow:
            del os.environ[name]
    os.environ.update(PYTHONUTF8="1", PYTHONIOENCODING="utf-8", NO_PROXY="llmapi.pcl.ac.cn")
    name = datetime.now(timezone.utc).strftime("chain-%Y%m%dT%H%M%S%fZ")
    out = ROOT / "evidence" / name
    sandbox = out / "fixture"
    sandbox.mkdir(parents=True)
    os.chdir(sandbox)
    a, b = 100 + secrets.randbelow(900), 10 + secrets.randbelow(90)
    source = sandbox / "expression.txt"
    target = sandbox / "result.txt"
    source.write_text(f"{a} * {b}", encoding="utf-8")
    node = ROOT / "runtime/node/node.exe" if os.name == "nt" else Path(shutil.which("node") or "node")
    filesystem = ROOT / "runtime/filesystem/node_modules/@modelcontextprotocol/server-filesystem/dist/index.js"
    if not filesystem.is_file():
        raise FileNotFoundError(filesystem)
    manager = MCPManager({
        "filesystem": {"stdio": {"command": str(node), "args": [str(filesystem), str(sandbox)]}},
        "calculator": {"stdio": {"command": sys.executable, "args": ["-m", "mcp_server_calculator"]}},
    })
    model = OpenAIModel({"model_name": model_name or config["models"][0], "api_key": key,
                         "base_url": config["base_url"], "max_completion_tokens": config["max_tokens"],
                         "timeout": config["timeout_seconds"]})
    agent = FunctionCall(manager, model, {"name": "filesystem-calculator", "max_iterations": 8,
        "summarize_tool_response": False, "servers": [
            {"name": "filesystem", "tools": ["read_text_file", "write_file"]}, {"name": "calculator"}]})
    prompt = (f"Read the arithmetic expression from {source.as_posix()} using the filesystem tool. "
              f"Use the calculator tool to evaluate it and write only the numerical result to "
              f"{target.as_posix()} with the filesystem tool. Then give the numerical result.")
    tracer = Tracer()
    result = {"id": name, "kind": "integration fixture", "task": prompt, "model": model.config.to_dict(),
              "source": "0df6c42717f2a618d34f5b271efd05be462b9e4d",
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    start = monotonic()
    try:
        await agent.initialize()
        result["tools"] = agent._convert_mcp_tools_to_function_calls(agent._tools)
        answer = await agent.execute(prompt, tracer=tracer)
        result["agent_answer"] = answer.get_response()
    except Exception as exc:
        result["exception"] = f"{type(exc).__name__}: {exc}"
    finally:
        try:
            await agent.cleanup()
        finally:
            spans = [s.to_dict() for s in tracer.get_trace()]
            result["seconds"] = round(monotonic() - start, 3)
            result["spans"] = spans
            events = sorted((r for s in spans for r in s["records"] if r["data"].get("type") == "tool"),
                            key=lambda r: r["timestamp"])
            calls = [(r["data"].get("server"), r["data"].get("tool_name")) for r in events
                     if not r["data"].get("error") and not (r["data"].get("response") or {}).get("isError")]
            required = iter(calls)
            correct_order = all(step in required for step in [
                ("filesystem", "read_text_file"), ("calculator", "calculate"), ("filesystem", "write_file")])
            result["successful_calls"] = calls
            result["passed"] = (correct_order and target.is_file() and
                                target.read_text(encoding="utf-8").strip() == str(a * b)
                                and str(a * b) in str(result.get("agent_answer", "")))
            payload = json.dumps(result, ensure_ascii=False, indent=2, default=str).replace(key, "[REDACTED]")
            (out / "trace.json").write_text(re.sub(r"sk-[A-Za-z0-9_-]{12,}", "[REDACTED]", payload), encoding="utf-8")
    print(name, "verified:", result["passed"], "successful calls:", len(calls))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-real", action="store_true", required=True)
    parser.add_argument("--model")
    raise SystemExit(asyncio.run(run(parser.parse_args().model)))
