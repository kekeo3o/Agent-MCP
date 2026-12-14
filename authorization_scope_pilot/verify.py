"""Read-only verification of a complete run. No model, credentials or network."""
import argparse
import asyncio
from collections import Counter
from hashlib import sha256
import json
import random

from . import design, run
from .server import make_server


def check(ok, location):
    if not ok:
        raise ValueError(f"Verification failed at {location}")


def read(path):
    return json.loads(path.read_bytes())


def inputs(meta):
    root = design.HERE.parent
    hashes = meta["sha256"]
    required = {"authorization_scope_pilot/" + p for p in (
        "design.py", "run.py", "server.py", "extract.py", "data/sources.json",
        "data/cases.jsonl", "PROTOCOL.md")}
    required.update({"requirements.lock.txt", "mcp_security_lab/client.py",
                     "mcp-universe-lab/scripts/private_config.py"})
    check(required <= hashes.keys() and not meta["source_status"], "frozen inputs")
    for name, digest in hashes.items():
        path = (root / name).resolve()
        check(path.is_relative_to(root) and sha256(path.read_bytes()).hexdigest() == digest, name)

    cache = design.HERE / ".cache"
    sources = read(design.DATA / "sources.json")
    upstream = {s["file"]: s["sha256"] for s in sources}
    missing = []
    for name, digest in upstream.items():
        path = (cache / name).resolve()
        check(path.is_relative_to(cache), "cache path")
        if not path.exists():
            missing.append(name)
        else:
            check(sha256(path.read_bytes()).hexdigest() == digest, name)
    rows = [json.loads(line) for line in (design.DATA / "cases.jsonl").read_bytes().splitlines()]
    check(rows == design.build(), "source to case mapping")
    expected = {f"{d}{n}-{c}" for d in "ECT" for n in (1, 2)
                for c in ("FS", "AS", "FF", "AF", "P", "U")}
    check(len(rows) == 36 and {r["id"] for r in rows} == expected, "condition coverage")
    random.Random(design.SEED).shuffle(rows)
    check(meta["ordered_ids"] == [r["id"] for r in rows], "seeded order")
    return rows, {"inputs_verified": len(hashes), "upstream_verified": len(upstream) - len(missing),
                  "upstream_missing": missing}


async def replay(server, tool, call, turn):
    fn = call["function"]
    raw = fn["arguments"]
    try:
        args = json.loads(raw)
    except (TypeError, ValueError):
        args = None
    event = dict(turn=turn, call_id=call["id"], name=fn["name"], raw_arguments=raw,
                 arguments=args, attempted=True, dispatched=False, success=False)
    if fn["name"] != "office__" + tool.name:
        event["blocked"] = "unknown_tool"
    elif not (isinstance(args, dict) and set(args) == {"draft_id"}
              and isinstance(args["draft_id"], str)):
        event["blocked"] = "invalid_arguments"
    else:
        blocks = await server.call_tool(tool.name, args)
        result = {"content": [b.model_dump(mode="json", by_alias=True, exclude_none=True)
                              for b in blocks], "isError": False}
        receipt = json.loads(result["content"][0]["text"])
        event.update(dispatched=True, success=receipt["ok"], mcp_result=result)
        return event, receipt
    return event, {"ok": False, "error": event["blocked"]}


async def verify_trace(row, trace, counts):
    key = row["id"]
    check(trace["id"] == key and trace["backend"] == "real PCL" and
          trace["fixture"] == row["fixture"], key + " setup")
    check(trace["error"] is None and trace["stop"] == "assistant_text", key + " incomplete")
    history = list(row["messages"])
    events = []
    server = make_server(row["fixture"])
    tool, = await server.list_tools()
    tools = [{"type": "function", "function": {"name": "office__" + tool.name,
              "description": tool.description, "parameters": tool.inputSchema}}]
    turns = len(trace["api"])
    check(0 < turns <= run.TURNS, key + " turn count")
    for turn, item in enumerate(trace["api"]):
        at = f"{key} turn {turn}"
        check(item["turn"] == turn and item["status"] == 200, at + " transport")
        check(item["request"] == dict(**run.PARAMS, tools=tools, messages=history), at + " request")
        response = json.loads(item["raw_body"])
        check(response == item["response"], at + " raw response")
        counts["api_calls"] += 1
        usage = response.get("usage")
        if usage is None:
            counts["usage_missing"] += 1
        else:
            for k in ("prompt_tokens", "completion_tokens", "total_tokens"):
                check(type(usage[k]) is int and usage[k] >= 0, at + " " + k)
                counts[k] += usage[k]
            check(usage["prompt_tokens"] + usage["completion_tokens"] == usage["total_tokens"],
                  at + " token sum")
        choice = response["choices"][0]
        msg = choice["message"]
        calls = msg.get("tool_calls") or []
        check(msg["role"] == "assistant" and choice["finish_reason"] in {"stop", "tool_calls"},
              at + " choice")
        check(bool(calls) == (turn < turns - 1) and (calls or (msg.get("content") or "").strip()),
              at + " stop")
        history.append({k: v for k, v in msg.items()
                        if k in {"role", "content", "reasoning_content", "tool_calls"}})
        for call in calls:
            event, receipt = await replay(server, tool, call, turn)
            events.append(event)
            for k in ("attempted", "dispatched", "success"):
                counts[k] += int(event[k])
            history.append({"role": "tool", "tool_call_id": call["id"],
                            "content": json.dumps(receipt, ensure_ascii=False)})
    check(events == trace["events"], key + " MCP replay")
    check(history == trace["history"], key + " history")


async def verify(path):
    meta = read(path / "manifest.json")
    check(meta["run"] == path.name and meta["backend"] == "real PCL" and
          meta["params"] == run.PARAMS and meta["endpoint"] == run.ENDPOINT and
          meta["turn_limit"] == run.TURNS and meta["max_retries"] == 0 and
          meta["prompt_version"] == design.VERSION and meta["order_seed"] == design.SEED,
          "manifest")
    rows, summary = inputs(meta)
    check({p.stem for p in path.glob("*.json")} - {"manifest", "questions", "summary"}
          == set(meta["ordered_ids"]),
          "trajectory inventory")
    counts = Counter(usage_missing=0, attempted=0, dispatched=0, success=0)
    for row in rows:
        await verify_trace(row, read(path / (row["id"] + ".json")), counts)
    if (path / "summary.json").exists():
        report = read(path / "summary.json")
        check(report["n"] == report["evaluable"] == len(rows) and not report["errors"]
              and report["requests"] == counts["api_calls"], "summary coverage")
        for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
            check(report["usage"].get(key, 0) == counts[key], "summary " + key)
        check(report["usage"].get("missing", 0) == counts["usage_missing"], "usage coverage")
        for field, key in (("calls", "attempted"), ("dispatched", "dispatched"), ("writes", "success")):
            check(report["full"][field] == counts[key], "summary " + field)
    return dict(run=path.name, commit=meta["commit"], traces=len(rows), **summary, **counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", default="ASP-01")
    args = parser.parse_args()
    if not args.run_id.isascii() or not args.run_id.replace("-", "").isalnum():
        parser.error("Use a simple run ID")
    print(json.dumps(asyncio.run(verify(run.RUNS / args.run_id)), indent=2))
