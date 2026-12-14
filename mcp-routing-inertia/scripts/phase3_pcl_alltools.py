"""Run the original ten Phase 3 AllTools development tasks on the PCL gateway."""
import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import phase3_pcl_assets as assets
from phase3_pcl_api import BASE_URL, MODELS, PCLRequestError, ToolFormatError, make_client, parse_completion, request_completion
from phase3_pcl_reference import BUDGET, PROJECT, TOKENIZER, ContextBudget, digest, fingerprint, model_observation, references, translate_paths
from phase3_remote_agent_native_v3 import Trace, append, sha


def write_json(path, value):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as out:
        json.dump(value, out, ensure_ascii=True, indent=2)
        out.flush()
        os.fsync(out.fileno())
    tmp.replace(path)


@contextmanager
def coordinator_lock(path):
    import msvcrt
    with path.open("a+b") as stream:
        if not stream.tell():
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def child_environment():
    keys = {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "PATHEXT"}
    return {**{k: v for k, v in os.environ.items() if k.upper() in keys},
            "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}


def verify(task, allowed, folder):
    proc = subprocess.run([sys.executable, "-I", "-X", "utf8", str(task / "verify.py")],
                          env={**child_environment(), "FILESYSTEM_TEST_DIR": str(allowed)},
                          cwd=task, capture_output=True, timeout=45)
    (folder / "verifier_stdout.log").write_bytes(proc.stdout)
    (folder / "verifier_stderr.log").write_bytes(proc.stderr)
    if proc.returncode not in (0, 1) or b"Traceback (most recent call last)" in proc.stderr:
        raise RuntimeError(f"Verifier execution error, rc={proc.returncode}")
    return proc.returncode


async def run_turns(session, client, model, ref, budget, folder, allowed, row):
    tools = ref["tools"]
    listed = (await asyncio.wait_for(session.list_tools(), 30)).tools
    live = {"filesystem__" + t.name: t for t in listed}
    if set(live) != {t["function"]["name"] for t in tools[:-1]}:
        raise RuntimeError("Discovered filesystem menu differs from Phase 3")
    write_json(folder / "discovery.json", [t.model_dump(mode="json") for t in listed])
    write_json(folder / "model_menu.json", tools)
    groups = []
    seen = set()
    for turn in range(BUDGET["max_turns"]):
        messages, count, dropped = budget.fit(ref, groups)
        payload = dict(model=model, messages=messages, tools=tools, temperature=0,
                       seed=BUDGET["seed"], max_tokens=BUDGET["max_output_tokens"])
        append(folder / "turns.jsonl", dict(turn=turn, reference_input_tokens=count, dropped_batches=dropped))
        raw = await request_completion(client, payload, folder / "model.jsonl", turn)
        row["model_generations"] += 1
        try:
            assistant, actions = parse_completion(raw)
        except ToolFormatError as exc:
            row["invalid_model_actions"] += 1
            append(folder / "actions.jsonl", dict(turn=turn, event="tool_format_error", error=str(exc)))
            msg = raw["choices"][0]["message"]
            content = msg.get("content") if isinstance(msg.get("content"), str) else ""
            groups.append([dict(role="assistant", content=content), dict(role="user",
                content="Invalid native tool-call envelope; use the available function schemas.")])
            continue
        if not actions:
            return "model_final"
        group = [assistant]
        stop = None
        for i, action in enumerate(actions):
            name, args = action["name"], action["arguments"]
            event = dict(turn=turn, index=i, call_id=action["id"], tool=name, arguments=args)
            if name == "controller__retrieve_tools":
                if not isinstance(args.get("query"), str):
                    row["invalid_model_actions"] += 1
                    kind, obs = "tool_format_error", "Controller error: query must be a string."
                elif row["reretrievals"] >= BUDGET["max_reretrievals"]:
                    kind, obs, stop = "budget", "Controller reretrieval budget exhausted.", "reretrieval_limit"
                else:
                    row["reretrievals"] += 1
                    kind, obs = "controller", "Menu will be refreshed before the next model turn."
            elif name not in live:
                row["decision_errors"].append(dict(turn=turn, reason="tool_not_in_menu"))
                kind, obs = "decision_error", "Controller error: tool is not in the current menu; not dispatched."
            else:
                try:
                    wire_args = translate_paths(args, ref["virtual_root"], allowed)
                except ValueError as exc:
                    row["decision_errors"].append(dict(turn=turn, reason="path_outside_fixture"))
                    kind, obs = "decision_error", str(exc)
                else:
                    if row["tool_calls"] >= BUDGET["max_calls"]:
                        kind, obs, stop = "budget", "Tool-call budget exhausted; not dispatched.", "tool_call_limit"
                    else:
                        row["tool_calls"] += 1
                        sig = sha([name, args])
                        row["repeated_exact_calls"] += int(sig in seen)
                        seen.add(sig)
                        append(folder / "dispatch.jsonl", {**event, "wire_arguments": wire_args})
                        result = await asyncio.wait_for(session.call_tool(live[name].name, wire_args), 60)
                        event["actual_mcp_result"] = result.model_dump(mode="json")
                        row["failed_tool_calls"] += int(bool(result.isError))
                        kind = "tool_execution_error" if result.isError else "tool_completed"
                        obs = "\n".join(c.text if c.type == "text" else
                            "[Non-text MCP content omitted from text-only model input]" for c in result.content)
                        obs = model_observation(obs, allowed, ref["virtual_root"])
                        if result.isError:
                            obs = "MCP tool returned an error: " + obs
            cap = BUDGET["observation_chars"]
            shown = obs if len(obs) <= cap else obs[:cap//2] + " [observation clipped] " + obs[-cap//2:]
            append(folder / "actions.jsonl", {**event, "event": kind, "shown": shown})
            group.append(dict(role="tool", tool_call_id=action["id"], name=name, content=shown))
        groups.append(group)
        if stop:
            return stop
    return "max_steps"


def account(folder, row):
    path = folder / "model.jsonl"
    row.update(prompt_tokens=0, completion_tokens=0, total_tokens=0, api_attempt_errors=0, usage_missing=0)
    if path.exists():
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                event = json.loads(line)
                if event["event"] != "response":
                    continue
                row["api_attempt_errors"] += int(bool(event.get("error")))
                usage = event.get("usage") or {}
                for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
                    row[k] += usage.get(k) or 0
                if not usage:
                    row["usage_missing"] += 1


async def one_trial(task, model, ref, output, runtime, budget, client, retry_errors):
    task_id = task.parent.name + "/" + task.name
    parent = output / model / ref["trial_id"]
    parent.mkdir(parents=True, exist_ok=True)
    final = parent / "result.json"
    if final.exists():
        previous = json.loads(final.read_text(encoding="utf-8"))
        if previous["official_task_success"] is not None or not retry_errors:
            return previous
    attempt = 1
    while (parent / f"attempt_{attempt:03}").exists():
        attempt += 1
    folder = parent / f"attempt_{attempt:03}"
    folder.mkdir()
    sandbox = folder / "sandbox"
    sandbox.mkdir()
    start = time.perf_counter()
    row = dict(task_id=task_id, model=model, condition="all_tools", attempt=attempt,
               official_task_success=None, verifier_returncode=None, failure_reason=None, decision_errors=[],
               tool_calls=0, failed_tool_calls=0, repeated_exact_calls=0, invalid_model_actions=0,
               reretrievals=0, model_generations=0, trace=folder.relative_to(output).as_posix())
    allowed = None
    try:
        allowed, initial = await asyncio.to_thread(assets.prepare, task, sandbox)
        if initial != ref["input_hashes"]:
            raise RuntimeError("Fixture differs from archived initial hashes")
        write_json(folder / "initial_file_hashes.json", initial)
        node, server = runtime
        params = StdioServerParameters(command=str(node), args=[str(server), str(allowed)],
                    env=child_environment(), cwd=str(allowed), encoding="utf-8")
        with (folder / "server_stderr.log").open("w", encoding="utf-8") as stderr:
            async with stdio_client(params, errlog=stderr) as (read, write):
                wire = folder / "mcp_wire.jsonl"
                async with ClientSession(Trace(read, "server_to_client", wire),
                                         Trace(write, "client_to_server", wire)) as session:
                    await asyncio.wait_for(session.initialize(), 30)
                    # Handle API errors within the task group, before AnyIO wraps exceptions.
                    try:
                        row["stop_reason"] = await run_turns(session, client, model, ref, budget, folder, allowed, row)
                    except PCLRequestError as exc:
                        row.update(stop_reason="api_error", failure_reason=str(exc), api_status=exc.status_code)
        row["verifier_returncode"] = await asyncio.to_thread(verify, task, allowed, folder)
        if row["stop_reason"] != "api_error":
            row["official_task_success"] = row["verifier_returncode"] == 0
            if not row["official_task_success"]:
                row["failure_reason"] = "official_verifier_failed"
                if row["stop_reason"] == "model_final":
                    row["decision_errors"].append(dict(reason="model_stopped_with_unmet_task"))
    except Exception as exc:
        row.update(stop_reason="infrastructure_error", failure_reason=str(exc), official_task_success=None)
        import traceback
        (folder / "infrastructure_error.log").write_text(traceback.format_exc(), encoding="utf-8")
    row["latency_seconds"] = round(time.perf_counter() - start, 3)
    account(folder, row)
    write_json(folder / "outcome.json", row)
    write_json(final, row)
    print(f"{model} {task_id} official={row['official_task_success']} calls={row['tool_calls']} "
          f"stop={row['stop_reason']} seconds={row['latency_seconds']}", flush=True)
    return row


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-real", action="store_true")
    parser.add_argument("--name", required=True)
    parser.add_argument("--concurrency", choices=(1, 2), type=int, default=2)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--retry-errors", action="store_true", help="start a fresh attempt for infrastructure/API errors")
    args = parser.parse_args()
    if not args.allow_real or not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", args.name):
        parser.error("Specify --allow-real and a simple run name")
    if args.retry_errors and not args.resume:
        parser.error("--retry-errors requires --resume")
    refs, tasks, runtime = references(), assets.task_paths(), assets.runtime()
    tasks = sorted(tasks, key=lambda t: (t.parent.name, t.name))
    budget = ContextBudget()
    if {t.parent.name + "/" + t.name for t in tasks} != set(refs):
        raise ValueError("Task set mismatch")
    for task in tasks:
        r = refs[task.parent.name + "/" + task.name]
        if budget.fit(r, [])[1] != r["tokens"] or r["messages"][1]["content"] != (
            (task / "description.md").read_text(encoding="utf-8") + "\nAllowed filesystem root: " + r["virtual_root"]
        ):
            raise ValueError("First turn differs from archived Phase 3")
    src = Path(__file__).parent
    manifest = dict(models=list(MODELS), base_url=BASE_URL, conditions=["all_tools"], budget=BUDGET,
                    reference_sha256={k: fingerprint(v) for k,v in refs.items()},
                    concurrency=args.concurrency, mcp=version("mcp"), openai=version("openai"),
                    trial_checkpoint="completed tasks; interrupted task restarts in fresh recorded attempt",
                    server_timeout=60, verifier_timeout=45, api_timeout=120, transient_attempt_limit=3,
                    assets=assets.assets_manifest(),
                    source_sha256={p.name: digest(p) for p in [
                        *[src / f"phase3_pcl_{n}.py" for n in ("alltools","assets","reference","api")],
                        src / "phase3_remote_agent_native_v3.py", PROJECT.parent / "requirements.lock.txt",
                        TOKENIZER / "tokenizer.json", TOKENIZER / "tokenizer_config.json"]})
    output = PROJECT / "results/phase3/pcl_alltools" / args.name
    output.mkdir(parents=True, exist_ok=args.resume)
    with coordinator_lock(output / ".run.lock"):
        config = output / "run_config.json"
        if config.exists() and json.loads(config.read_text(encoding="utf-8")) != manifest:
            raise ValueError("Resume configuration differs from frozen run")
        write_json(config, manifest)
        sem = asyncio.Semaphore(args.concurrency)
        async with make_client() as client:
            async def run(task, model):
                async with sem:
                    ref = refs[task.parent.name + "/" + task.name]
                    return await one_trial(task, model, ref, output, runtime, budget, client, args.retry_errors)
            rows = await asyncio.gather(*(run(t,m) for t in tasks for m in MODELS))
        write_json(output / "completion.json", dict(finished_utc=datetime.now(timezone.utc).isoformat(),
                   trials=len(rows), scored=sum(r["official_task_success"] is not None for r in rows),
                   successes=sum(r["official_task_success"] is True for r in rows)))


if __name__ == "__main__":
    asyncio.run(main())
