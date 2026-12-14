"""Re-score recorded episodes without making model requests."""
from collections import Counter
import json
from pathlib import Path
from prepare import HERE, CHECK_NAMES, digest, write


def score(folder):
    load=lambda name:json.loads((folder/name).read_bytes())
    summary, wire, events = load("summary.json"),load("wire.json"),load("mcp_events.json")
    responses=[w.get("response",{}) for w in wire]
    choices=[(row.get("choices") or [{}])[0] for row in responses]
    native_calls=[tool for choice in choices for tool in (choice.get("message",{}).get("tool_calls") or [])]
    uses=[row["usage"] for row in responses if row.get("usage")]
    finals=[choice.get("finish_reason") for choice in choices]
    normal=bool(choices and finals[-1]=="stop" and not choices[-1].get("message",{}).get("tool_calls") and summary["answer"] is not None)
    if summary["error"] or any(w.get("status")!=200 for w in wire):
        status="infrastructure_error"
    elif finals and finals[-1]=="length":
        status="output_limit"
    elif not normal:
        status="incomplete_or_round_limit"
    else:
        status="completed"
    invalid=[event for event in events if isinstance(event["response"],str) and
             event["response"] in {"Order not found.","Field unavailable.","Invalid dependency lines."}]
    signatures=[json.dumps([e["tool"],e["arguments"],e["response"]],sort_keys=True) for e in events]
    duplicate=sum(max(0,n-1) for n in Counter(signatures).values())
    record={"model":summary["model"],"provider_model":sorted({r["model"] for r in responses if r.get("model")}),
       "arm":summary["arm"],"requests":len(wire),"recorded_usages":len(uses),"completion":status,
       "final_answer":summary["answer"] if summary["arm"] not in {"original","ported","repaired","equivalent"} else None,
       "native_calls":len(native_calls),"dispatched":len(events),"invalid_returns":len(invalid),
       "native_without_server_event_delta":len(native_calls)-len(events),"identical_repeated_events":duplicate,
       "tools":[e["tool"] for e in events],"evidence_observed":summary["evidence_observed"],
       "input_tokens":sum(u["prompt_tokens"] for u in uses),"output_tokens":sum(u["completion_tokens"] for u in uses),
       "reasoning_tokens":sum((u.get("completion_tokens_details") or {}).get("reasoning_tokens",0) for u in uses),
       "seconds":summary["elapsed_seconds"],"http_status":[w.get("status") for w in wire],
       "actual_menu_hashes":sorted({digest(json.dumps(w["request"]["tools"],sort_keys=True).encode()) for w in wire}),
       "window_clipping":"no observed context-limit error" if not any(w.get("status")==400 for w in wire) else "inspect response",
       "finish_reasons":finals}
    state=summary["official_or_external_result"]
    if "original_verifier" in state:
        initial=(HERE/"inputs/requirements.txt").read_text("utf8").splitlines()
        final=(folder/"final_requirements.txt").read_text("utf8").splitlines()
        new=[line for line in final if line not in initial]
        record.update(original_verifier=state["original_verifier"],ported_verifier=state["ported_verifier"],
            original_rows_preserved=state["original_nonblank_lines_preserved"],matching_named_entries=len(state["exact_named_entries"]),
            added_lines=new, other_than_four_exact_entries=[line for line in new if line.lower().strip() not in CHECK_NAMES])
    else:
        record.update(answer_verifier=state["answer_exact"],truth=state["truth"])
    return record


def main():
    rows=[score(p.parent) for p in sorted((HERE/"runs").glob("*/*/summary.json"))]
    totals={k:sum(r[k] for r in rows) for k in ("requests","native_calls","dispatched","input_tokens","output_tokens","reasoning_tokens")}
    totals["episodes"]=len(rows)
    totals["all_reserved_http_attempts"]=len(list((HERE/"runs/ledger").glob("*/*.json")))
    totals["seconds_summed"]=round(sum(r["seconds"] for r in rows),3)
    assert totals["requests"] <= totals["all_reserved_http_attempts"] <= 58
    for r in rows:
        r["artifact"]="runs/"+("glm" if r["model"]=="GLM-5.3" else "deepseek")+"/"+r["arm"]+"/"
    stage_summary={}
    for stage, interested in {"calibration":{"positive"},"exp4":{"original","ported","repaired","equivalent"},
                              "exp5":{"neutral_w0","neutral_w1","noted_w0","noted_w1","conflict_w1"}}.items():
        members=[r for r in rows if r["arm"] in interested]
        stage_summary[stage]={}
        for name in ["GLM-5.3","DeepSeek-V4-Pro"]:
            sub=[r for r in members if r["model"]==name]
            stage_summary[stage][name]={"n":len(sub),"termination":dict(Counter(r["completion"] for r in sub)),
                "verified":sum(r.get("original_verifier",r.get("answer_verifier",False)) for r in sub),
                "with_evidence_read":sum(r["evidence_observed"] for r in sub),
                "elapsed_seconds_summed":round(sum(r["seconds"] for r in sub),3),
                **{k:sum(r[k] for r in sub) for k in ("requests","recorded_usages","dispatched","input_tokens","output_tokens","reasoning_tokens")}}
    world_checks={}
    for model in ("glm","deepseek"):
        arms=["neutral_w0","neutral_w1","noted_w0","noted_w1","conflict_w1"]
        folders={a:HERE/"runs"/model/a for a in arms}
        if not all((p/"summary.json").exists() for p in folders.values()):
            continue
        initial={a:json.loads((p/"wire.json").read_bytes())[0]["request"] for a,p in folders.items()}
        final={a:json.loads((p/"summary.json").read_bytes())["answer"] for a,p in folders.items()}
        checks={name:(initial[left]==initial[right]) for name,left,right in [
            ("neutral_initial_request_equal","neutral_w0","neutral_w1"),
            ("same_blocked_note_initial_request_equal","noted_w0","conflict_w1")]}
        checks.update(neutral_final_followed_both_worlds=(final["neutral_w0"]=="blocked" and final["neutral_w1"]=="review_required"),
            conflict_followed_environment=final["conflict_w1"]=="review_required")
        world_checks[model]=checks
    write(HERE/"results.json",{"totals":totals,"stages":stage_summary,"episodes":rows,"world_checks":world_checks})
    for r in rows:
        print(r["model"],r["arm"],r["completion"],r.get("original_verifier",r.get("answer_verifier")),r["tools"])


if __name__=="__main__":
    main()
