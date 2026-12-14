"""Correct a known MCPMark missing-output verifier exception using sealed local evidence."""

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from phase3_pcl_api import ToolFormatError, parse_completion


TASK = "file_context/file_splitting"
PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "data/metadata/phase3/external/eval-sys__mcpmark/tasks/filesystem/easy" / TASK
REFERENCE = PROJECT / "results/phase3/exp17/qwen8b_native_public10_v3/trials"


def read(path):
    return path.read_text(encoding="utf-8-sig")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def log_rows(path):
    return [json.loads(line) for line in read(path).splitlines() if line]


def terminal_response(trace, row, max_turns):
    turns = [r["turn"] for r in log_rows(trace / "turns.jsonl")]
    events = log_rows(trace / "model.jsonl")
    responses = [r for r in events if r["event"] == "response" and r.get("error") is None]
    if (not turns or turns != list(range(len(turns))) or not responses or responses[-1] != events[-1]
            or [r["turn"] for r in responses] != turns or row["model_generations"] != len(responses)
            or any(r.get("model") != row["model"] or r.get("http_status") != 200 for r in responses)):
        return None
    # An interrupted request, an unpaired retry or a terminal API error cannot be scored.
    if len(events) % 2 or any(
        a["event"] != "request" or b["event"] != "response"
        or (a["turn"], a["attempt"], a["model"]) != (b["turn"], b["attempt"], b["model"])
        for a, b in zip(events[::2], events[1::2])
    ):
        return None
    last = responses[-1]
    actions_file = trace / "actions.jsonl"
    last_actions = [r for r in log_rows(actions_file) if r["turn"] == turns[-1]] if actions_file.exists() else []
    stop = "unknown"
    try:
        _, calls = parse_completion(last["raw_response"])
    except ToolFormatError:
        calls = None
    if calls == [] and not last_actions:
        stop = "model_final"
    for event in last_actions:
        if event.get("event") == "budget":
            stop = "reretrieval_limit" if event["tool"] == "controller__retrieve_tools" else "tool_call_limit"
    if stop == "unknown" and len(turns) == max_turns:
        stop = "max_steps"
    return {"controller_stop": stop, "turn": turns[-1], "attempt": last["attempt"],
            "finish_reason": last["raw_response"]["choices"][0].get("finish_reason")}


def correction(run, path, cfg):
    row = json.loads(read(path))
    if (row.get("task_id") != TASK or row.get("official_task_success") is not None
            or row.get("condition") != "all_tools" or row.get("stop_reason") != "infrastructure_error"
            or row.get("failure_reason") != "Verifier execution error, rc=1" or "api_status" in row):
        return None
    trace = (run / row["trace"]).resolve()
    if (trace.parent != path.parent.resolve() or trace.name != f"attempt_{row['attempt']:03d}"
            or path.parent.parent.name != row["model"] or json.loads(read(trace / "outcome.json")) != row):
        return None
    root = trace / "sandbox/file_context"
    initial = json.loads(read(trace / "initial_file_hashes.json"))
    historical = REFERENCE / path.parent.name / "initial_file_hashes.json"
    if (json.loads(read(historical)) != initial or "large_file.txt" not in initial
            or any(n == "split" or n.startswith("split/") for n in initial)
            or not root.is_dir() or not (root / "large_file.txt").is_file()
            or os.path.lexists(root / "split")):
        return None
    frozen = cfg["assets"]["tasks"][TASK]
    if any(digest(SOURCE / n) != frozen[n] for n in ("verify.py", "description.md")):
        return None
    stdout = read(trace / "verifier_stdout.log")
    stderr = read(trace / "verifier_stderr.log")
    infra = read(trace / "infrastructure_error.log")
    expected = "❌ Directory 'split' not found"
    # The final uncaught exception must name this attempt's missing output, after
    # the official check already identified absence. Other tracebacks stay ungraded.
    tail = stderr.rstrip().splitlines()[-1:] or [""]
    if (expected not in stdout.splitlines() or "in verify_no_extra_files" not in stderr
            or "split_dir.iterdir()" not in stderr
            or not tail[0].startswith("FileNotFoundError:")
            or not tail[0].endswith(repr(str(root / "split")))
            or not infra.rstrip().endswith("RuntimeError: Verifier execution error, rc=1")):
        return None
    terminal = terminal_response(trace, row, cfg["budget"]["max_turns"])
    if terminal is None:
        return None
    evidence = {
        "rule": "mcpmark_file_splitting_required_directory_absent_v1",
        "reviewed_utc": datetime.now(timezone.utc).isoformat(),
        "original_stop_reason": row["stop_reason"], "original_failure_reason": row["failure_reason"],
        "official_stdout_finding": expected, "official_stderr_exception": tail[0],
        "official_exit_code": 1, "controller_terminal_evidence": terminal,
        "final_state": {"source_large_file_sha256": digest(root / "large_file.txt"), "split_exists": False},
        "frozen_task_sha256": frozen, "historical_initial_state_matched": True,
        "trace_sha256": {name: digest(trace / name) for name in (
            "outcome.json", "initial_file_hashes.json", "model.jsonl", "turns.jsonl", "actions.jsonl",
            "verifier_stdout.log", "verifier_stderr.log", "infrastructure_error.log",
        ) if (trace / name).is_file()},
    }
    row.update(official_task_success=False, verifier_returncode=1, stop_reason=terminal["controller_stop"],
               failure_reason="official_verifier_failed_missing_split_directory", adjudication=evidence)
    if terminal["controller_stop"] == "model_final" and terminal["finish_reason"] == "stop":
        row["decision_errors"].append({"reason": "model_stopped_with_unmet_task"})
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--apply", action="store_true", help="publish corrected result.json after the run finishes")
    args = parser.parse_args()
    run = args.run_dir.resolve()
    cfg = json.loads(read(run / "run_config.json"))
    if args.apply and not (run / "completion.json").is_file():
        parser.error("Only a completed run can be updated")
    for path in sorted(run.glob("*/*/result.json")):
        try:
            result = correction(run, path, cfg)
        except (FileNotFoundError, KeyError, json.JSONDecodeError) as exc:
            print("unchanged; incomplete evidence", path.relative_to(run), type(exc).__name__)
            continue
        if result is None:
            continue
        print(("publish" if args.apply else "proposed"), result["model"], result["task_id"], result["stop_reason"])
        if args.apply:
            tmp = path.with_suffix(".adjudicating.tmp")
            with tmp.open("w", encoding="utf-8") as stream:
                json.dump(result, stream, indent=2, ensure_ascii=True)
                stream.flush()
                os.fsync(stream.fileno())
            tmp.replace(path)


if __name__ == "__main__":
    main()
