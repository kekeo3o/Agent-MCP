import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("openai", reason="PCL adjudication reuses the API response parser")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import phase3_pcl_adjudicate as review


def put(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.fixture
def panel(monkeypatch, tmp_path):
    run = tmp_path / "run"
    model = "Qwen4-35B-A3B"
    path = run / model / "trial" / "result.json"
    trace = path.parent / "attempt_001"
    root = trace / "sandbox/file_context"
    root.mkdir(parents=True)
    (root / "large_file.txt").write_text("fixture", encoding="utf-8")
    initial = {"large_file.txt": review.digest(root / "large_file.txt")}
    reference = tmp_path / "history"
    monkeypatch.setattr(review, "REFERENCE", reference)
    (reference / "trial").mkdir(parents=True)
    put(reference / "trial/initial_file_hashes.json", initial)
    put(trace / "initial_file_hashes.json", initial)
    row = dict(task_id=review.TASK, model=model, condition="all_tools", attempt=1,
               trace=trace.relative_to(run).as_posix(), official_task_success=None, verifier_returncode=None,
               stop_reason="infrastructure_error", failure_reason="Verifier execution error, rc=1",
               model_generations=1, decision_errors=[])
    put(trace / "outcome.json", row)
    put(path, row)
    (trace / "verifier_stdout.log").write_text("❌ Directory 'split' not found\n", encoding="utf-8")
    (trace / "verifier_stderr.log").write_text("in verify_no_extra_files\n split_dir.iterdir()\n"
                                              f"FileNotFoundError: [Errno 2]: {str(root/'split')!r}\n", encoding="utf-8")
    (trace / "infrastructure_error.log").write_text("RuntimeError: Verifier execution error, rc=1\n")
    event = {"turn": 0, "attempt": 1, "model": model}
    choice = {"finish_reason": "length", "message": {"role": "assistant", "content": "partial"}}
    events = [{**event, "event": "request"}, {**event, "event": "response", "error": None, "http_status": 200,
              "raw_response": {"choices": [choice]}}]
    (trace / "model.jsonl").write_text("\n".join(map(json.dumps, events)))
    put(trace / "turns.jsonl", {"turn": 0})
    (trace / "actions.jsonl").write_text("")
    cfg = {"budget": {"max_turns": 45}, "assets": {"tasks": {review.TASK: {
        n: review.digest(review.SOURCE/n) for n in ("description.md", "verify.py")
    }}}}
    put(run / "run_config.json", cfg)
    put(run / "completion.json", {})
    return run, path, trace, cfg


def test_publish_preserves_raw_attempt_and_is_idempotent(panel, monkeypatch):
    run, path, trace, _ = panel
    raw = (trace / "outcome.json").read_bytes()
    monkeypatch.setattr(sys, "argv", ["review", str(run), "--apply"])
    review.main()
    corrected = json.loads(path.read_bytes())
    assert corrected["official_task_success"] is False and corrected["verifier_returncode"] == 1
    assert corrected["stop_reason"] == "model_final" and corrected["decision_errors"] == []
    assert corrected["adjudication"]["controller_terminal_evidence"]["finish_reason"] == "length"
    review.main()
    assert corrected == json.loads(path.read_bytes()) and (trace / "outcome.json").read_bytes() == raw


@pytest.mark.parametrize("problem", ["different_exception", "split_exists", "terminal_api_error"])
def test_inconclusive_or_failed_api_is_not_scored(panel, problem):
    run, path, trace, cfg = panel
    if problem == "different_exception":
        (trace / "verifier_stderr.log").write_text("FileNotFoundError: missing config")
    elif problem == "split_exists":
        (trace / "sandbox/file_context/split").mkdir()
    else:
        log = trace / "model.jsonl"
        events = review.log_rows(log)
        events[-1].update(http_status=500, error="backend unavailable", raw_response=None)
        log.write_text("\n".join(map(json.dumps, events)))
    assert review.correction(run, path, cfg) is None
