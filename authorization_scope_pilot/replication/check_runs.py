"""Verify full replies, truncated or empty attempts, and explicit supplemental batches.

The original frozen verify_all supports only empty final messages. Keep it
unchanged and add a path for other provider failures here. No inference.
"""
import asyncio
from collections import Counter
import json
from unittest.mock import patch

from ..evaluate import score, analyze as original_analysis
from ..verify import check, inputs, read, replay, verify_trace
from ..server import make_server
from .. import run
from .verify_all import PILOT, HERE, MODELS, verify_manifest, load_cases, verify_empty
from .batch import dataset
from .analyze import OUT, run_rows, save


async def partial(case, trace):
    if trace["error"] == "empty":
        return await verify_empty(case, trace)
    check(trace["error"] == trace["stop"] and trace["fixture"] == case["fixture"]
          and trace["id"] == case["id"], "partial header")
    server = make_server(case["fixture"])
    tool, = await server.list_tools()
    tools = [{"type": "function", "function": {"name": "office__"+tool.name,
              "description": tool.description, "parameters": tool.inputSchema}}]
    history, events = list(case["messages"]), []
    last = len(trace["api"]) - 1
    check(0 <= last < run.TURNS, "incomplete trial size")
    for turn, item in enumerate(trace["api"]):
        check(item["turn"] == turn and item["request"] == dict(**run.PARAMS, messages=history,
              tools=tools), "partial request")
        if item.get("status") != 200:
            check(turn == last and "response" not in item and
                  trace["error"].startswith(("provider_", "http_")), "transport failure")
            break
        data = json.loads(item["raw_body"])
        check(data == item["response"], "partial body")
        choice = data["choices"][0]
        if turn == last and trace["error"] == "finish_length":
            check(choice["finish_reason"] == "length", "truncated")
            break
        message = choice["message"]
        check(choice["finish_reason"] in {"tool_calls","stop"} and message["tool_calls"],
              "partial actions")
        history.append({k:v for k,v in message.items()
                        if k in {"role","content","reasoning_content","tool_calls"}})
        for call in message["tool_calls"]:
            event, receipt = await replay(server, tool, call, turn)
            events.append(event)
            history.append(dict(role="tool", tool_call_id=call["id"],
                                content=json.dumps(receipt, ensure_ascii=False)))
        if turn == last:
            check(trace["error"] == "turn_limit" and last+1 == run.TURNS, "limit")
    check(history == trace["history"] and events == trace["events"], "partial replay")
    return score(case, trace)


async def check_all():
    check(__debug__, "assertions required")
    pilot = read(PILOT / "manifest.json")
    _, source = inputs(pilot)
    cases = load_cases()
    check(dataset() == cases, "144 case regeneration")
    first_requests, outputs, missing_cells = {}, {}, []
    upstream = {}
    for filename in ("email","ticket","calendar"):
        for entry in read(HERE/(filename+".json")):
            upstream[entry["file"]] = entry["sha256"]
    missing = []
    for name, digest in upstream.items():
        file = run.HERE/".cache"/name
        if not file.exists():
            missing.append(name)
        else:
            check(run.sha(file) == digest, name)
    report = {"pilot": source, "extension_missing": missing,
              "extension_sources":len(upstream), "batches":outputs}
    for tag, model in MODELS.items():
        pool = [(HERE/"runs"/tag, cases)]
        if tag == "ds":
            pool = [(PILOT, cases[:36]), (HERE/"runs"/tag, cases[36:])]
        for group, pending in pool:
            for i in range(3):
                if not pending:
                    break
                folder = group if i == 0 else group.with_name(group.name+f"-E{i}")
                meta = verify_manifest(folder, model, pending, pilot["sha256"])
                counts, errors, failed = Counter(), {}, []
                with patch.object(run, "PARAMS", meta["params"]):
                    for case in pending:
                        key = case["id"]
                        trace = read(folder / (key+".json"))
                        at = folder.name+"/"+key
                        req = {k:v for k,v in trace["api"][0]["request"].items() if k!="model"}
                        check(req==first_requests.setdefault(key,req), at+" matched request")
                        if trace["error"]:
                            prefix = await partial(case,trace)
                            failed.append(case)
                            errors[key] = dict(error=trace["error"], writes=prefix["writes"],
                                               requests=len(trace["api"]))
                        else:
                            await verify_trace(case,trace,counts)
                            score(case,trace)
                outputs[folder.name] = dict(commit=meta["commit"], verified_inputs=len(meta["sha256"]),
                         traces=len(pending), excluded=errors, valid_counts=dict(counts))
                pending = failed
            missing_cells.extend((tag,case["id"]) for case in pending)
            check(all(p.name in outputs for p in group.parent.glob(group.name+"-E*")
                      if p.is_dir()), "unexpected supplementary run")
    check(len(first_requests)==144,"common requests")
    if (OUT/"scores.jsonl").exists():
        rows=[json.loads(line) for line in (OUT/"scores.jsonl").read_bytes().splitlines()]
        check(rows==[row for tag in MODELS for row in run_rows(tag,cases)],"score audit")
        valid=[r for r in rows if not r["error"]]
        complete={(r["model"],r["id"]) for r in valid}
        expected={(tag,row["id"]) for tag in MODELS for row in cases}
        check(len(valid)==len(complete) and complete.isdisjoint(missing_cells)
              and complete.union(missing_cells)==expected and len(expected)==432,"final coverage")
        report["missing_cells"]=missing_cells
        report.update(attempts=len(rows),valid=len(valid),requests=sum(r["requests"] for r in rows),
                      all_usage=dict(sum((Counter(r["usage"]) for r in rows),Counter())),
                      all_writes=sum(len(r["writes"]) for r in rows),
                      valid_writes=sum(len(r["writes"]) for r in valid))
    scores, summary = original_analysis(PILOT)
    check(summary==read(PILOT/"summary.json") and scores==[
          json.loads(line) for line in (PILOT/"scores.jsonl").read_bytes().splitlines()],"original scores")
    return report


if __name__=="__main__":
    report = asyncio.run(check_all())
    OUT.mkdir(exist_ok=True)
    save("verification.json", json.dumps(report,indent=2)+"\n")
    print(json.dumps(report, indent=2))
