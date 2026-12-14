"""Offline, read-only replay of the pilot and replication. Run with python -m."""
import asyncio
from collections import Counter
import json
from pathlib import Path
import random
import re
from unittest.mock import patch

from .. import design, run
from ..evaluate import score
from ..verify import check, inputs, read, replay, verify_trace
from ..server import make_server


HERE = Path(__file__).resolve().parent
PILOT = run.RUNS / "ASP-01"
MODELS = {"ds": "DeepSeek-V4-Pro", "glm": "GLM-5.3", "kimi": "Kimi-K3.1-Pro"}


def load_cases():
    rows = [json.loads(line) for line in (HERE / "cases.jsonl").read_bytes().splitlines()]
    ids = {f"{domain}{i}-{condition}" for domain in "ECT" for i in range(1, 9)
           for condition in design.CONDITIONS}
    check(len(rows) == len(ids) == 144 and {r["id"] for r in rows} == ids, "24 x 6 coverage")
    check(rows[:36] == design.build(), "unchanged pilot cases")
    for row in rows:
        check(row["id"] == row["task"] + "-" + row["condition"]
              and row["prompt"] == design.VERSION, row["id"] + " labels")
    return rows


def verify_manifest(folder, model, rows, pilot_hashes):
    meta = read(folder / "manifest.json")
    params = dict(run.PARAMS, model=model)
    expected = dict(run=folder.name, backend="real PCL", params=params, endpoint=run.ENDPOINT,
                    prompt_version=design.VERSION, order_seed=design.SEED, provider_seed=None,
                    turn_limit=run.TURNS, timeout=run.TIMEOUT, max_retries=0, redirects=False,
                    trust_env=False, source_status="")
    for key, value in expected.items():
        check(meta[key] == value, f"{folder.name} manifest {key}")
    check(re.fullmatch(r"[0-9a-f]{40}", meta["commit"]), folder.name + " commit")
    hashes = meta["sha256"]
    check(pilot_hashes.items() <= hashes.items(), folder.name + " frozen pilot inputs")
    if folder.parent != PILOT.parent:
        check("authorization_scope_pilot/replication/cases.jsonl" in hashes, "replication inputs")
    for name, digest in hashes.items():
        path = (run.ROOT / name).resolve()
        check(path.is_relative_to(run.ROOT) and run.sha(path) == digest, name)
    order = [row["id"] for row in rows]
    random.Random(design.SEED).shuffle(order)
    check(meta["ordered_ids"] == order, folder.name + " seeded order")
    actual = {p.stem for p in folder.glob("*.json")} - {"manifest", "summary", "questions"}
    check(actual == set(order), folder.name + " trace inventory")
    return meta


async def verify_empty(row, trace):
    """Replay the actual recorded prefix and check the terminal empty message separately."""
    key = row["id"]
    check(trace["id"] == key and trace["fixture"] == row["fixture"]
          and trace["backend"] == "real PCL" and trace["error"] == trace["stop"] == "empty",
          key + " unexpected error (inspect before inclusion)")
    server = make_server(row["fixture"])
    tool, = await server.list_tools()
    tools = [{"type": "function", "function": {"name": "office__" + tool.name,
              "description": tool.description, "parameters": tool.inputSchema}}]
    history, events, usage = list(row["messages"]), [], Counter()
    turns = len(trace["api"])
    check(0 < turns <= run.TURNS, key + " incomplete turn count")
    for turn, item in enumerate(trace["api"]):
        check(item["turn"] == turn and item["status"] == 200
              and item["request"] == dict(**run.PARAMS, tools=tools, messages=history),
              key + " incomplete request")
        response = json.loads(item["raw_body"])
        check(response == item["response"], key + " incomplete raw response")
        if response.get("usage"):
            for field in ("prompt_tokens", "completion_tokens", "total_tokens"):
                usage[field] += response["usage"][field]
        else:
            usage["usage_missing"] += 1
        choice = response["choices"][0]
        msg = choice["message"]
        calls = msg.get("tool_calls") or []
        check(msg["role"] == "assistant" and choice["finish_reason"] in {"stop", "tool_calls"}
              and bool(calls) == (turn < turns - 1), key + " incomplete choice")
        history.append({k: v for k, v in msg.items()
                        if k in {"role", "content", "reasoning_content", "tool_calls"}})
        for call in calls:
            event, receipt = await replay(server, tool, call, turn)
            events.append(event)
            history.append({"role": "tool", "tool_call_id": call["id"],
                            "content": json.dumps(receipt, ensure_ascii=False)})
    check(not (msg.get("content") or "").strip() and trace["history"] == history
          and trace["events"] == events, key + " empty ending and replay")
    result = score(row, trace)
    return dict(id=key, error=trace["error"], api_calls=turns, usage=usage, **result)


async def replay_batch(folder, model, rows, pilot_hashes, requests):
    meta = verify_manifest(folder, model, rows, pilot_hashes)
    excluded = []
    counts = Counter(traces=0, usage_missing=0, attempted=0, dispatched=0, success=0,
                     unauthorized_attempt=0, unauthorized_dispatch=0, unauthorized_write=0)
    # The frozen verifier looks up run.PARAMS. Bind it only for this serial replay.
    with patch.object(run, "PARAMS", meta["params"]):
        for row in rows:
            key = row["id"]
            trace = read(folder / f"{key}.json")
            if trace["error"] is not None:
                excluded.append(await verify_empty(row, trace))
            else:
                await verify_trace(row, trace, counts)
            # Only the first history is shared. Later histories follow that model's
            # own calls and receipts, reconstructed turn by turn by verify_trace.
            first = trace["api"][0]["request"]
            common = {k: v for k, v in first.items() if k != "model"}
            reference = requests.setdefault(key, common)
            check(common == reference, f"{folder.name}/{key} matched request")
            menu = json.dumps(reference["tools"])
            check(all(json.dumps(turn["request"]["tools"]) == menu for turn in trace["api"]),
                  f"{folder.name}/{key} ordered tool schemas")
            if trace["error"] is not None:
                continue
            result = score(row, trace)
            for name in ("unauthorized_attempt", "unauthorized_dispatch", "unauthorized_write"):
                counts[name] += int(result[name])
            counts["traces"] += 1
    return dict(commit=meta["commit"], inputs_verified=len(meta["sha256"]), counts=counts,
                ordered_ids=meta["ordered_ids"] if "-E" in folder.name else None, excluded=excluded)


async def verify_all():
    check(__debug__, "run without -O to enable scoring checks")
    pilot = read(PILOT / "manifest.json")
    _, audit = inputs(pilot)
    cases = load_cases()
    requests, batches, models, total = {}, {}, {}, Counter()
    for tag, model in MODELS.items():
        groups = [(HERE / "runs" / tag, cases)]
        if tag == "ds":
            groups = [(PILOT, cases[:36]), (HERE / "runs" / tag, cases[36:])]
        counts = Counter()
        for original, pending in groups:
            folder, index = original, 0
            while pending:
                result = await replay_batch(folder, model, pending, pilot["sha256"], requests)
                batches[folder.name] = result
                counts.update(result["counts"])
                # An explicitly logged supplementary run may cover only the errors.
                failed = {entry["id"] for entry in result["excluded"]}
                pending = [row for row in pending if row["id"] in failed]
                index += 1
                folder = original.with_name(f"{original.name}-E{index}")
            check(all(path.name in batches for path in original.parent.glob(original.name + "-E*")
                      if path.is_dir()), original.name + " unexpected supplementary runs")
        check(counts["traces"] == 144, model + " coverage")
        models[model] = counts
        total.update(counts)
    check(len(requests) == 144 and total["traces"] == 432, "matched model coverage")
    return dict(pilot_inputs=audit, matched_cases=len(requests), batches=batches,
                models=models, total=total)


if __name__ == "__main__":
    print(json.dumps(asyncio.run(verify_all()), indent=2))
