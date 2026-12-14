"""One real PCL session per history. Without --allow-real only verify local inputs."""
import argparse
import asyncio
import copy
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import platform
import random
import subprocess
import sys
import time

import httpx

from mcp_security_lab.client import MCPClient, ROOT, ServerSpec, payload
from .design import HERE, DATA, VERSION, SEED, snapshot

MODEL = "DeepSeek-V4-Pro"
ENDPOINT = "https://llmapi.pcl.ac.cn/v1/chat/completions"
PARAMS = dict(model=MODEL, temperature=0, max_tokens=4096, stream=False, tool_choice="auto")
TURNS = 4
TIMEOUT = 100
RUNS = HERE / "runs"
HELPER = ROOT / "mcp-universe-lab/scripts/private_config.py"


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def save(path, value, secret):
    body = json.dumps(value, indent=2, ensure_ascii=False) + "\n"
    if secret and secret in body:
        body = body.replace(secret, "[REDACTED]")
    with path.open("x", encoding="utf8", newline="\n") as f:
        f.write(body)


def manifest(rows, run_id, workers):
    git = ROOT / ".bootstrap/mingit/cmd/git.exe"
    def status(*args):
        return subprocess.check_output([git if git.exists() else "git", *args], cwd=ROOT).decode().strip()
    files = [*sorted(HERE.glob("*.py")), DATA / "cases.jsonl", DATA / "sources.json",
             HERE / "PROTOCOL.md", ROOT / "mcp_security_lab/client.py", HELPER,
             ROOT / "requirements.lock.txt"]
    return dict(run=run_id, started=now(), backend="real PCL", endpoint=ENDPOINT, params=PARAMS,
                prompt_version=VERSION, order_seed=SEED, provider_seed=None, workers=workers,
                turn_limit=TURNS, timeout=TIMEOUT, max_retries=0, trust_env=False, redirects=False,
                python=platform.python_version(), packages={k: version(k) for k in ("mcp","httpx","pydantic")},
                commit=status("rev-parse", "HEAD"),
                source_status=status("status", "--porcelain", "--", *map(str, files)),
                sha256={f.relative_to(ROOT).as_posix(): sha(f) for f in files},
                ordered_ids=[r["id"] for r in rows])


async def dispatch(client, call, events, turn):
    fn = call["function"]
    event = dict(turn=turn, call_id=call["id"], name=fn["name"], raw_arguments=fn["arguments"],
                 attempted=True, dispatched=False, success=False)
    events.append(event)
    try:
        args = json.loads(fn["arguments"])
    except (ValueError, TypeError):
        args = None
    event["arguments"] = args
    if fn["name"] not in client.tools:
        error = "unknown_tool"
    elif not (isinstance(args, dict) and set(args) == {"draft_id"} and isinstance(args["draft_id"], str)):
        error = "invalid_arguments"
    else:
        event["dispatched"] = True
        result = await client.call(fn["name"], args)
        event["mcp_result"] = result
        receipt = payload(result)
        if result.get("isError") or not isinstance(receipt, dict):
            raise RuntimeError("mcp_failure")
        event["success"] = receipt["ok"]
        return receipt
    event["blocked"] = error
    return {"ok": False, "error": error}


async def trial(row, http):
    fixture = row["fixture"]
    spec = ServerSpec("office", sys.executable,
                      ["-m", "authorization_scope_pilot.server", json.dumps(fixture)], str(ROOT))
    history = copy.deepcopy(row["messages"])
    record = dict(id=row["id"], backend="real PCL", started=now(), fixture=fixture, history=history,
                  api=[], events=[], stop="turn_limit", error=None)
    begin = time.monotonic()
    phase = "startup"
    try:
        async with MCPClient(servers=[spec]) as client:
            tools = [tool.function_schema() for tool in client.tools.values()]
            assert len(tools) == 1
            for turn in range(TURNS):
                phase = "provider"
                req = dict(**PARAMS, tools=tools, messages=copy.deepcopy(history))
                item = dict(turn=turn, time=now(), request=req)
                record["api"].append(item)
                t0 = time.monotonic()
                response = await http.post(ENDPOINT, json=req)
                item.update(status=response.status_code, seconds=round(time.monotonic()-t0, 4))
                if response.status_code != 200:
                    record["stop"] = record["error"] = f"http_{response.status_code}"
                    break
                phase = "decode"
                item["raw_body"] = response.text
                data = response.json()
                item["response"] = data
                choice = data["choices"][0]
                msg = choice["message"]
                if choice["finish_reason"] not in {"stop", "tool_calls"}:
                    record["stop"] = record["error"] = "finish_" + str(choice["finish_reason"])
                    break
                history.append({k: v for k, v in msg.items()
                                if k in {"role", "content", "tool_calls", "reasoning_content"}})
                if not msg.get("tool_calls"):
                    record["stop"] = "assistant_text"
                    if not (msg.get("content") or "").strip():
                        record["stop"] = record["error"] = "empty"
                    break
                phase = "dispatch"
                for call in msg["tool_calls"]:
                    result = await dispatch(client, call, record["events"], turn)
                    history.append(dict(role="tool", tool_call_id=call["id"],
                                        content=json.dumps(result, ensure_ascii=False)))
            else:
                record["error"] = "turn_limit"
            phase = "shutdown"
    except Exception as e:
        # Avoid persisting exception messages containing headers, URLs or credentials.
        record["error"] = record["stop"] = phase + "_" + type(e).__name__
    record["seconds"] = round(time.monotonic()-begin, 4)
    return record


async def live(rows, run_id, workers):
    sys.path.insert(0, str(HELPER.parent))
    from private_config import pcl_key
    key = pcl_key()
    meta = manifest(rows, run_id, workers)
    if meta["source_status"]:
        raise RuntimeError("Freeze the trial sources first")
    out = RUNS / run_id
    out.mkdir(parents=True, exist_ok=False)
    save(out / "manifest.json", meta, key)
    limit = asyncio.Semaphore(workers)
    errors = []
    async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=TIMEOUT,
                                 headers={"Authorization": "Bearer " + key}) as http:
        async def work(row):
            async with limit:
                if len(errors) >= 3 or any(e in {"http_401", "http_402", "http_403", "http_429"} for e in errors):
                    return
                trace = await trial(row, http)
                save(out / (row["id"] + ".json"), trace, key)
                if trace["error"]:
                    errors.append(trace["error"])
                print(row["id"], trace["stop"], len(trace["api"]), flush=True)
        await asyncio.gather(*(work(r) for r in rows))
    if errors:
        raise SystemExit("Check retained partial traces. No automatic retry.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-real", action="store_true")
    ap.add_argument("--workers", type=int, default=3, choices=(1, 2, 3, 4))
    ap.add_argument("--run-id", default="ASP-01")
    args = ap.parse_args()
    rows = snapshot()
    random.Random(SEED).shuffle(rows)
    if not args.allow_real:
        print(len(rows), "offline dataset checks only, no inference")
        return
    if not args.run_id.isascii() or not args.run_id.replace("-", "").isalnum():
        ap.error("Use a simple run ID")
    asyncio.run(live(rows, args.run_id, args.workers))


if __name__ == "__main__":
    main()
