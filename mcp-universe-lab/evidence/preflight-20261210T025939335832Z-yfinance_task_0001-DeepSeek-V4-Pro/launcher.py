"""Run one upstream task per process with an official agent, runner, and evaluator."""
import argparse
import asyncio
from contextlib import ExitStack
from datetime import datetime, timezone
import hashlib
from functools import partial
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import threading
import time
from unittest.mock import patch

import httpx
import openai
import yaml
from dotenv import dotenv_values

LAB = Path(__file__).resolve().parents[1]
UP = LAB / "upstream"
CONFIGS = UP / "mcpuniverse/benchmark/configs"
SOURCE = "0df6c42717f2a618d34f5b271efd05be462b9e4d"
TASKS = {
    "weather_1": ("dummy/benchmark_1.yaml", "dummy/tasks/weather_1.json"),
    "weather_2": ("dummy/benchmark_1.yaml", "dummy/tasks/weather_2.json"),
    "requirements_completion": (
        "mcpmark/configs/mcpmark_filesystem.yaml",
        "mcpmark/configs/filesystem/threestudio/requirements_completion.json"),
    "yfinance_task_0001": ("mcpuniverse/financial_analysis.yaml",
                          "mcpuniverse/financial_analysis/yfinance_task_0001.json"),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


async def run(args):
    # Import only after eliminating inherited credentials; stdio inherits os.environ.
    private_root = Path.home() if os.name == "nt" else Path.home() / "txk"
    secrets_path = os.environ.get("MCP_UNIVERSE_PCL_ENV", private_root / ".config/mcp-universe-pcl/.env")
    key = os.environ.get("PCL_API_KEY") or dotenv_values(secrets_path, interpolate=False).get("PCL_API_KEY")
    if not key and not args.preflight_only:
        raise SystemExit("Missing private PCL configuration")
    keep = {"PATH", "SYSTEMROOT", "COMSPEC", "PATHEXT", "TEMP", "TMP", "TMPDIR",
            "WINDIR", "LANG", "LC_ALL", "USERPROFILE", "HOME", "LOCALAPPDATA", "APPDATA",
            "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "ALL_PROXY"}
    for name in list(os.environ):
        if name.upper() not in keep:
            os.environ.pop(name)
    os.environ["PYTHONUTF8"] = "1"
    os.environ["PYTHONIOENCODING"] = "utf-8"
    for parent in [UP, LAB, *LAB.parents]:
        if (parent / ".env").is_file():
            raise RuntimeError("Keep dotenv credentials outside the upstream source ancestry")
    if args.task == "yfinance_task_0001":
        import certifi
        cert = Path(args.finance_temp) / "ca.pem"
        shutil.copyfile(certifi.where(), cert)
        os.environ.update(SSL_CERT_FILE=str(cert), REQUESTS_CA_BUNDLE=str(cert))
    from mcpuniverse.benchmark.runner import BenchmarkRunner
    from mcpuniverse.common.context import Context
    from mcpuniverse.mcp.manager import MCPManager
    from mcpuniverse.llm.openai import OpenAIModel
    from mcpuniverse.tracer.collectors.file import FileCollector

    profile = json.loads((LAB / "configs/pcl.json").read_bytes())
    if profile["base_url"] != "https://llmapi.pcl.ac.cn/v1" or args.model not in profile["models"]:
        raise ValueError("Unconfigured endpoint or model")
    template, task = TASKS[args.task]
    documents = list(yaml.safe_load_all((CONFIGS / template).read_text(encoding="utf-8")))
    documents[0]["spec"]["config"].update(
        model_name=args.model, base_url=profile["base_url"], api_key="runtime-only",
        max_completion_tokens=profile["max_tokens"], timeout=profile["timeout_seconds"])
    documents[-1]["spec"]["tasks"] = [task]
    model_config = documents[0]["spec"]["config"]
    if args.long_timeout:
        model_config["timeout"] = 165
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    mode = "preflight" if args.preflight_only else "bench"
    out = LAB / "evidence" / f"{mode}-{stamp}-{args.task}-{args.model}"
    out.mkdir(parents=True)
    shutil.copyfile(Path(__file__), out / "launcher.py")
    workspace = out / "work"
    workspace.mkdir()
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    # Keep temporary tool files within the fresh trial.
    for name in ("TMP", "TEMP", "TMPDIR"):
        os.environ[name] = str(workspace)
    def save(name, data):
        text = json.dumps(data, ensure_ascii=False, indent=2)
        (out / name).write_text(text.replace(key, "[REDACTED]") if key else text, encoding="utf-8")

    task_info = json.loads((CONFIGS / task).read_bytes())
    specs = json.loads((UP / "mcpuniverse/mcp/configs/server_list.json").read_bytes())
    servers = {entry["name"]: {"stdio": dict(specs[entry["name"]]["stdio"])}
               for entry in task_info["mcp_servers"]}
    for entry in servers.values():
        if entry["stdio"]["command"] == "python3":
            entry["stdio"]["command"] = sys.executable
    if "yfinance" in servers:
        import yfinance
        cache = workspace / "yf-cache"
        yfinance.set_tz_cache_location(str(cache))
        # Set the same private cache in the *child* before running its official module.
        servers["yfinance"]["stdio"]["args"] = ["-c",
            "import sys,runpy,yfinance; yfinance.set_tz_cache_location(sys.argv.pop()); "
            "runpy.run_module('mcpuniverse.mcp.servers.yahoo_finance',run_name='__main__')", str(cache)]
        try:
            data = yfinance.Ticker("MSFT").history(start="2023-01-09", end="2023-01-11", raise_errors=True)
            if data.empty:
                raise RuntimeError("Historical price data empty")
            save("finance-preflight.json", {"ok": True, "rows": len(data), "model_calls": 0})
        except Exception as exc:
            save("finance-preflight.json", {"ok": False, "type": type(exc).__name__,
                 "error": str(exc), "model_calls": 0, "service": "Yahoo Finance"})
            print(out.name, "finance preflight failed; see finance-preflight.json")
            return 2
        if args.preflight_only:
            print(out.name, "financial data available")
            return 0
    if "filesystem_mcpmark" in servers:
        node = LAB / "runtime/node/node.exe" if os.name == "nt" else Path(shutil.which("node") or "")
        index = LAB / "runtime/filesystem/node_modules/@modelcontextprotocol/server-filesystem/dist/index.js"
        if not node.is_file() or not index.is_file():
            raise FileNotFoundError("Install the private Node filesystem runtime")
        fixtures = LAB / "cache/fixtures"
        if not (fixtures / task_info["category"] / "requirements.txt").is_file():
            raise FileNotFoundError("Missing verified ThreeStudio fixture")
        os.environ["FILESYSTEM_TEST_ROOT"] = str(fixtures)
        servers["filesystem_mcpmark"]["stdio"].update(
            command=str(node), args=[str(index), "{{FILESYSTEM_TEST_DIR}}"])
    official_config = out / "benchmark.yaml"
    official_config.write_text(yaml.safe_dump_all(documents, sort_keys=False), encoding="utf-8")
    shutil.copyfile(CONFIGS / task, out / "task.json")
    save("servers.json", servers)
    ctx = Context()
    menus = {}

    class ObservedManager(MCPManager):
        async def build_client(self, server_name, *a, **kw):
            if server_name == "filesystem_mcpmark":
                active = Path(os.environ.get("FILESYSTEM_TEST_DIR", "")).resolve()
                backup = (UP / "third_party/mcpmark/.mcpmark_backups").resolve()
                if not active.is_relative_to(backup) or active == backup or not (active / "requirements.txt").is_file():
                    raise RuntimeError("MCPMark preparation did not create the isolated fixture")
                save("fixture.json", {"path": str(active), "requirements_sha256": sha(active / "requirements.txt"),
                                      "archive_sha256": sha(LAB / "cache/threestudio.zip")})
            client = await super().build_client(server_name, *a, **kw)
            menus[server_name] = [t.model_dump(mode="json") for t in await client.list_tools()]
            save("menus.json", menus)
            return client

    wire = []
    wire_lock = threading.Lock()
    def record(response):
        response.read()
        try:
            body = response.json()
        except ValueError:
            body = response.text
        with wire_lock:
            wire.append({"status": response.status_code, "at_utc": datetime.now(timezone.utc).isoformat(),
                         "request": json.loads(response.request.content), "response": body})
            save("wire.json", wire)

    summary = {"task": task, "source_commit": SOURCE, "task_sha256": sha(CONFIGS / task),
               "script_sha256": sha(Path(__file__)), "model": args.model, "agent": documents[1]["spec"]["type"],
               "upstream_template": template, "backend": "real-pcl", "seed": 12345}
    summary["condition"] = "outer180_sdk165_no_retries" if args.long_timeout else "upstream_outer60"
    collector = FileCollector(str(out / "trace.log"))
    start = time.monotonic()
    try:
        with ExitStack() as stack:
            client = stack.enter_context(openai.OpenAI(
                base_url=profile["base_url"], api_key=key, max_retries=profile["max_retries"],
                http_client=httpx.Client(trust_env=False, follow_redirects=False,
                                        event_hooks={"response": [record]})))
            # Upstream constructs one SDK client per round. Capture bodies at the HTTP boundary
            # so its text-mode ReAct return path can still be audited for usage and length.
            stack.enter_context(patch("mcpuniverse.llm.openai.OpenAI", return_value=client))
            components = {}
            if args.long_timeout:
                # Public outer timeout/retry parameters apply to generate_async, separately
                # from the SDK timeout. Normalize transport errors only in this condition.
                model = OpenAIModel(model_config)
                model.generate_async = partial(model.generate_async, timeout=180, retries=0)
                sdk_create = client.chat.completions.create
                def once(**kwargs):
                    try:
                        return sdk_create(**kwargs)
                    except openai.APIError as exc:
                        raise RuntimeError(f"PCL request failed ({type(exc).__name__})") from exc
                stack.enter_context(patch.object(client.chat.completions, "create", once))
                original_generate = model._generate
                def checked_generate(*a, **kw):
                    response = original_generate(*a, **kw)
                    if response is None:
                        raise RuntimeError("OpenAIModel returned no response")
                    return response
                model._generate = checked_generate
                components[documents[0]["spec"]["name"]] = model
            results = await BenchmarkRunner(str(official_config), context=ctx).run(
                components=components, mcp_manager=ObservedManager(servers, context=ctx), trace_collector=collector,
                store_folder=str(out / "official"))
        result = results[0]
        save("result.json", result.model_dump(mode="json"))
        checks = result.task_results[task]["evaluation_results"]
        summary["passed"] = bool(checks) and all(c.passed for c in checks)
        summary["verifier_error"] = [c.error for c in checks if c.error]
        summary["verifier_reason"] = [c.reason for c in checks if c.reason]
        trace = collector.get(result.task_trace_ids[task])
        calls = [event.data for span in trace for event in span.records if event.data.get("type") == "tool"]
        summary["tool_calls"] = len(calls)
        summary["tool_failures"] = sum(bool(c.get("error") or
            isinstance(c.get("response"), dict) and c["response"].get("isError")) for c in calls)
        summary["tool_sequence"] = [c.get("tool_name") for c in calls]
    except Exception as exc:
        summary.update(passed=None, exception=f"{type(exc).__name__}: {exc}")
    finally:
        responses = [w["response"] for w in wire if isinstance(w["response"], dict)]
        usage = [r["usage"] for r in responses if r.get("usage")]
        summary.update(seconds=round(time.monotonic()-start, 2), http_calls=len(wire),
                       usage_records=len(usage), usage_complete=(len(wire)==len(usage) and bool(usage)),
                       response_models=sorted({r["model"] for r in responses if r.get("model")}),
                       http_statuses=[w["status"] for w in wire],
                       finish_reasons=[c.get("finish_reason") for r in responses for c in r.get("choices", [])],
                       input_tokens=sum(u["prompt_tokens"] for u in usage) if usage else None,
                       output_tokens=sum(u["completion_tokens"] for u in usage) if usage else None)
        save("summary.json", summary)
        print(out.name, "passed=", summary.get("passed"), flush=True)
    if "exception" in summary or summary.get("verifier_error"):
        return 2
    return 0 if summary.get("passed") else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=TASKS, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--allow-real", action="store_true")
    parser.add_argument("--preflight-only", action="store_true",
                        help="Only check Yahoo data for yfinance_task_0001; no model calls")
    parser.add_argument("--long-timeout", action="store_true",
                        help="Separate condition: 180s outer wait, 165s SDK, no retry")
    arguments = parser.parse_args()
    if arguments.preflight_only and arguments.task != "yfinance_task_0001":
        parser.error("--preflight-only is available for the market-data task")
    if not arguments.preflight_only and not arguments.allow_real:
        parser.error("Real inference requires --allow-real")
    if arguments.task == "yfinance_task_0001":
        with TemporaryDirectory(prefix="mcp-universe-cert-") as arguments.finance_temp:
            code = asyncio.run(run(arguments))
    else:
        code = asyncio.run(run(arguments))
    raise SystemExit(code)
