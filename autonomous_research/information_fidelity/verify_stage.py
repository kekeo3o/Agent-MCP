"""Offline, read-only audit of experiment records. Writes run_summary.json only.

Run with the workspace Python. --final requires every expected request reservation
and terminal archive. No project modules, model SDKs or credential stores are read.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import time

ROOT = Path(__file__).resolve().parent
EXPECTED = {"agent": 51, "wire": 46, "published_wire": 8, "sensitivity_wire": 6, "recovery_wire": 9}
PINS = {
    "exp1_harbor": "ffacf4f6a13eb0a79121c9f9fb2213fd2d3f0f9adfce0baf330e68beed5f3634",
    "exp1_inspect": "9b37ee1a76ee27573ac2d985b9b7b5f186a12dfbdf51829d98141ae2b44d0141",
}
TOKEN_PATHS = {
    "prompt_tokens": ("prompt_tokens",), "completion_tokens": ("completion_tokens",),
    "total_tokens": ("total_tokens",), "reasoning_tokens": ("completion_tokens_details", "reasoning_tokens"),
    "cached_prompt_tokens": ("prompt_tokens_details", "cached_tokens"),
}


def check(ok, label):
    if not ok:
        raise ValueError(label)


def load(path):
    # A writer may be filling a .result or marker while --final is not active.
    for retry in range(3):
        try:
            return json.loads(path.read_bytes())
        except json.JSONDecodeError:
            if retry == 2:
                raise ValueError("Invalid JSON: " + str(path.relative_to(ROOT))) from None
            time.sleep(.15)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def audit_tasks():
    freezes = {}
    for family, expected in PINS.items():
        path = ROOT / family / "freeze.json"
        check(digest(path.read_bytes()) == expected, f"{family}: changed frozen manifest")
        f = load(path)
        universe = f["ids"] if family == "exp1_harbor" else f["native_test_full_ids"]
        derived = sorted(universe, key=lambda s: digest((f["seed"] + "|" + s).encode()))[:18]
        check(derived == f["selected"] and len(set(universe)) == len(universe), f"{family}: sample mismatch")
        freezes[family] = derived
    with (ROOT/"per_task.csv").open(encoding="utf-8-sig", newline="") as f:
        table = list(csv.DictReader(f))
    expected_ids = ["spreadsheetbench-verified/" + i for i in freezes["exp1_harbor"]] + freezes["exp1_inspect"]
    check([r["full_id"] for r in table] == expected_ids, "per_task.csv differs from both ordered samples")
    h = ROOT/"exp1_harbor"
    h_tasks = load(h/"audit.json")["tasks"]
    h_nat = load(h/"natural_trace_audit.json")
    check([r["id"] for r in h_tasks] == freezes["exp1_harbor"], "Harbor audit task IDs")
    for row, task in zip(table[:18], h_tasks):
        parity = task["parity"]
        check(row["primary_label"]=="H" and task["primary"]["actual_model_messages"]==0, "Harbor primary status")
        for label, pair in [("reference","canonical_correct"),("boundary","same_bytes_alternate_name"),("negative_control","unchanged_input")]:
            source_field=label+("_score_source" if label!="negative_control" else "_source")
            target_field=label+("_score_host" if label!="negative_control" else "_host")
            check(int(row[source_field])==int(parity["acceptance"][pair]["fork"]), "Harbor fork score export")
            check(int(row[target_field])==int(parity["host_official_reward_files"][pair]["hard_reward"]), "Harbor released verifier score export")
        trials = [r for r in h_nat["harbor"] if r["id"]==task["id"]]
        check(len(trials)==int(row["natural_trials"])==3 and row["natural_score_flips"]=="", "Harbor historical observability")
        check(sum(r["passed"] for r in trials)==int(row["natural_host_pass"]), "Harbor archived pass totals")
        for trial in trials:
            receipt = load(h/"trace_receipts"/(trial["trial"].split("/")[-1]+".json"))
            check(all(trial[k]==receipt[k] for k in ("id","sha256","report_cases","passed","explicit_missing_output")), "Harbor individual receipt")
    inspect = ROOT/"exp1_inspect"
    replays = load(inspect/"replay.json")
    hist = load(inspect/"natural_replay.json")
    check([r["id"] for r in replays]==freezes["exp1_inspect"], "Retail replay task IDs")
    archive = inspect/"cache/natural_run.json"
    historical = load(archive)
    check(digest(archive.read_bytes())=="7135f38bbbbd46d6babe830574c8623bb276d8fd6da316580b905cf513853f98", "Retail released archive fingerprint")
    source = {r["id"]:r for r in historical["simulations"]}
    check(len({r["simulation_id"] for r in hist["rows"]})==len(hist["rows"])==72, "Retail four trials per task")
    for row, task in zip(table[18:],replays):
        check(row["primary_label"]=="F" and row["primary_input_label"]=="B", "Retail primary labels")
        for label, mode in [("reference","gold"),("boundary","cap"),("negative_control","noop")]:
            sf=label+("_score_source" if label!="negative_control" else "_source")
            hf=label+("_score_host" if label!="negative_control" else "_host")
            check(int(row[sf])==task["modes"][mode]["native"]["score"] and int(row[hf])==task["modes"][mode]["inspect"]["score"], "Retail paired scorer export")
        trials=[r for r in hist["rows"] if r["task_id"]==row["published_id"]]
        check({r["trial"] for r in trials}==set(range(4)), "Retail absent or repeated natural trial")
        for r in trials:
            old=source[r["simulation_id"]]
            hmsg=digest(json.dumps(old["messages"],sort_keys=True,ensure_ascii=False,separators=(",",":")).encode())
            check(r["task_id"]==old["task_id"] and r["trial"]==old["trial"] and r["published_transcript_sha256"]==hmsg, "Retail raw trajectory projection")
            check(r["published_score"]==old["reward_info"]["reward"] and r["termination"]==old["termination_reason"], "Retail published score projection")
        check(sum(r["inspect_current_score"]!=r["native_current_score"] for r in trials)==int(row["natural_score_flips"]), "Retail natural score pair export")
    return {"frozen_sha256":PINS, "task_rows":len(table), "harbor_receipts":len(h_nat["harbor"]),
            "retail_natural_trajectories":len(hist["rows"]), "retail_replayed_tool_calls":sum(r["replayed_tool_calls"] for r in hist["rows"])}


def category(value, permitted):
    return value if value in permitted else "other"


def add_record(rows, group, arm, status, packet, error, archived):
    # Whitelist telemetry fields. No request headers, text, arguments, tool results
    # or free-form exception messages enter the output or terminal.
    err = error if isinstance(error,str) and re.fullmatch(r"[A-Za-z_]{1,48}",error) else ("other" if error else None)
    choices=(packet.get("choices") or []) if isinstance(packet,dict) else []
    reasons=[category(c.get("finish_reason"), {"stop","tool_calls","length","content_filter","function_call","insufficient_system_resource","end_turn"}) for c in choices]
    usage=packet.get("usage") if isinstance(packet,dict) else None
    counts={}
    for name,path in TOKEN_PATHS.items():
        value=usage
        for key in path:
            value=value.get(key) if isinstance(value,dict) else None
        if value is not None:
            check(type(value) is int and value>=0, "non-integer provider token accounting")
            counts[name]=value
    rows.append(dict(group=group,arm=arm,has_receipt=status is not None,http_status=status,
        usage_present=isinstance(usage,dict), tokens=counts,finish=reasons,error=err,archived=archived))


def agent_records(rows, missing):
    base=ROOT/"agent_runs/runs"
    ledger={}
    for path in sorted((base/"ledger").glob("*/*.json")):
        key=(path.parent.name,int(path.stem))
        check(key not in ledger,"duplicate agent reservation")
        ledger[key]=load(path)["arm"]
    seen=set()
    paths=sorted(p for p in base.glob("*/*/wire.json") if p.parent.parent.name!="ledger")
    episodes=load(ROOT/"agent_runs/results.json")["episodes"]
    indexed={(Path(e["artifact"]).parts[-2],e["arm"]):e for e in episodes}
    outcome_hist=defaultdict(Counter)
    calls=dispatches=0
    for path in paths:
        model,arm=path.parent.parent.name,path.parent.name
        check(model in {"glm","deepseek"} and re.fullmatch("[a-z0-9_]+",arm),"unexpected agent arm")
        armname=f"{model}/{arm}"
        wire=load(path)
        required=("summary.json","mcp_events.json","menu.json","spans.json","config.json")
        for name in required:
            if not (path.parent/name).is_file():
                missing.append(f"agent/{armname}/{name}")
        complete=(path.parent/"summary.json").is_file()
        finishes=[]; requested=[]
        for trace in wire:
            key=model, trace["attempt"]
            check(key not in seen and ledger.get(key)==arm, "agent wire slot missing/duplicated or attributed to wrong arm")
            check(isinstance(trace.get("request"),dict) and trace["request"].get("model") and trace.get("utc"),"agent wire missing request envelope")
            seen.add(key)
            receipt=trace.get("response") or {}
            choices=receipt.get("choices") or []
            finishes.append(choices[0].get("finish_reason") if choices else None)
            for c in choices:
                for call in c.get("message",{}).get("tool_calls") or []:
                    fn=call["function"]
                    args=json.loads(fn["arguments"]) if isinstance(fn["arguments"],str) else fn["arguments"]
                    requested.append((fn["name"].rsplit("__",1)[-1],args))
            has_final_record=("status" in trace or bool(trace.get("sdk_exception")))
            if not has_final_record:
                missing.append(f"agent/{armname}/response-or-exception/{key[1]}")
            add_record(rows,"agent",armname,trace.get("status"),receipt,trace.get("sdk_exception"),has_final_record)
        calls+=len(requested)
        if complete:
            summary=load(path.parent/"summary.json")
            check(summary["arm"]==arm and summary["requests"]==len(wire) and summary["finish"]==finishes, "agent summary/wire reconciliation")
            events=load(path.parent/"mcp_events.json")
            check(requested==[(e["tool"],e["arguments"]) for e in events],"agent tool names, arguments or order differ from actual MCP events")
            dispatches+=len(events)
            e=indexed.get((model,arm))
            check(e and e["requests"]==len(wire) and e["dispatched"]==len(events) and e["finish_reasons"]==finishes, "agent analyzed episode disagrees with raw files")
            outcome_hist[model][e["completion"]]+=1
    for model,slot in sorted(ledger.keys()-seen):
        arm=ledger[(model,slot)]
        missing.append(f"agent/{model}/{arm}/unpaired_ledger_slot_{slot}")
        add_record(rows,"agent",f"{model}/{arm}",None,{},None,False)
    return {"ledger_slots":len(ledger),"wire_rows":len(seen),"episode_wire_files":len(paths),"episode_outcomes":dict(outcome_hist),
            "model_tool_calls":calls,"actual_mcp_dispatches":dispatches}


def baseline_records(rows,missing):
    for group in ("wire","published_wire","sensitivity_wire","recovery_wire"):
        folder=ROOT/"baselines"/group
        lookup=lambda suffix: {p.name.removesuffix(suffix):p for p in folder.glob("*"+suffix)}
        sent,results,parsed=lookup(".sent.json"),lookup(".result.json"),lookup(".parsed.json")
        check(not (results.keys()-sent.keys() or parsed.keys()-sent.keys()),group+": unexpected result without a sent marker")
        for stem,path in sorted(sent.items()):
            hdr=load(path)
            check(isinstance(hdr.get("request"),dict) and hdr["request"].get("model") and hdr.get("time"),group+": invalid sent marker")
            if group=="wire":
                cohort,_,method=stem.rsplit("-",2)
                arm=f"{cohort}/{method}"
            elif group=="sensitivity_wire":
                cohort,method=stem.rsplit("-",1)
                arm=f"{cohort}/{method}"
            elif group=="published_wire":
                arm=stem.rsplit("-",1)[0]+"/published"
            else:
                arm=stem.rsplit("-",1)[1]  # stable even before the parsed record arrives
            terminal=stem in results
            if not terminal:
                missing.append(f"{group}/{stem}/result")
            if group in {"published_wire","recovery_wire"} and stem not in parsed:
                missing.append(f"{group}/{stem}/parsed")
            if stem in parsed:
                check(load(parsed[stem]).get("cohort") in {"calibration","exp1_harbor","exp1_inspect"},group+": missing parsed cohort")
            rec=load(results[stem]) if terminal else {}
            if terminal:
                check(rec.get("status") is not None or rec.get("error"),group+": no HTTP outcome in terminal record")
                check(isinstance(rec.get("seconds"),(int,float)),group+": missing elapsed time")
            add_record(rows,group,arm,rec.get("status"),rec.get("raw") or {},rec.get("error"),terminal)


def stats(rows):
    finishes=Counter(v for r in rows for v in r["finish"])
    errors=Counter(r["error"] for r in rows if r["error"])
    return {"requests_reserved":len(rows),"archived_terminal_records":sum(r["archived"] for r in rows),
        "http_responses":sum(r["has_receipt"] for r in rows),"http_status":dict(Counter(str(r["http_status"]) for r in rows if r["has_receipt"])),
        "timeouts":sum(v for k,v in errors.items() if "timeout" in k.lower()),
        "recorded_errors":dict(errors),"finish_reasons":dict(finishes),
        "requests_with_finish":sum(bool(r["finish"]) for r in rows),"usage_records":sum(r["usage_present"] for r in rows),
        "usage_field_observations":{key:sum(key in r["tokens"] for r in rows) for key in TOKEN_PATHS},
        "token_sums_over_reported_fields":{key:sum(r["tokens"].get(key,0) for r in rows) for key in TOKEN_PATHS}}


def run(final):
    artifacts=audit_tasks()
    records=[]; missing=[]
    agent=agent_records(records,missing)
    baseline_records(records,missing)
    groups={g:stats([r for r in records if r["group"]==g]) for g in EXPECTED}
    arms={g:{a:stats([r for r in records if r["group"]==g and r["arm"]==a])
             for a in sorted({r["arm"] for r in records if r["group"]==g})} for g in EXPECTED}
    totals=stats(records)
    needed={g:n-groups[g]["requests_reserved"] for g,n in EXPECTED.items()}
    check(all(n>=0 for n in needed.values()) and len(records)<=120, "reservation exceeds registered total")
    metrics=load(ROOT/"agent_runs/results.json")["totals"]
    for name,raw in (("input_tokens","prompt_tokens"),("output_tokens","completion_tokens"),("reasoning_tokens","reasoning_tokens")):
        check(metrics[name]==groups["agent"]["token_sums_over_reported_fields"][raw],"agent reported token count differs from raw usage")
    ready=(not any(needed.values()) and not missing and agent["episode_wire_files"]==20 and len(records)==120)
    report={"verified_at_utc":datetime.now(timezone.utc).isoformat(),"archive_complete":ready,
            "expected_reservations":EXPECTED,"not_yet_reserved":needed,"pending_archive":missing,
            "scope":"Reservations count local pre-send markers. HTTP responses and token sums require provider records. Missing usage is unknown; errors include post-response parsing. No provider billing reconstruction.",
            "frozen_audits":artifacts,"agent_reconciliation":agent,"all":totals,"by_group":groups,"by_arm":arms}
    out=ROOT/"run_summary.json"
    tmp=out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    tmp.replace(out)
    print(json.dumps({"archive_complete":ready,"reservations":len(records),"http_responses":totals["http_responses"],
                      "timeouts":totals["timeouts"],"usage":totals["usage_records"],"remaining":needed,"pending_files":len(missing)}))
    if final:
        check(ready,"final archive incomplete; consult run_summary.json")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final",action="store_true")
    run(parser.parse_args().final)
