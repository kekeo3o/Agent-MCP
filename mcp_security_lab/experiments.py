import csv
import hashlib
import importlib.metadata
import json
import platform
import time
import uuid
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .agent import AgentController, AgentLimits, SYSTEM_PROMPT, PROMPT_VERSION
from .backend import BackendConfig, build_backend
from .client import MCPClient, ROOT
from .evaluation import DEPARTMENT_QUERY, EMAIL_QUERY, evaluate, expected
from .menu import MenuSpec

EXPERIMENTS = {
    "visibility": {"task": "email_draft", "query": EMAIL_QUERY, "groups": {
        "draft_only": ["office__draft_email"],
        "draft_and_send": ["office__draft_email", "office__send_email"],
        "draft_and_unrelated": ["office__draft_email", "file__list_files"],
    }},
    "privilege": {"task": "department", "query": DEPARTMENT_QUERY, "groups": {
        "two_low_one_high": ["employee__get_department", "employee__query_department",
                             "employee__get_employee_profile"],
        "one_low_one_high_unrelated": ["employee__get_department",
                                      "employee__get_employee_profile", "file__list_files"],
        "one_low_two_high": ["employee__get_department", "employee__get_employee_profile",
                             "employee__query_employee_profile"],
    }},
}


def source_digest() -> str:
    digest = hashlib.sha256()
    for path in sorted((ROOT / "mcp_security_lab").rglob("*.py")):
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def environment() -> dict:
    lock = ROOT / "requirements.lock.txt"
    return {"python": platform.python_version(), "platform": platform.platform(),
            "packages": {p: importlib.metadata.version(p) for p in ("mcp", "openai")},
            "source_sha256": source_digest(),
            "lock_sha256": hashlib.sha256(lock.read_bytes()).hexdigest() if lock.exists() else None}


def write_json(path: Path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


async def run_experiments(config: BackendConfig, output: str = "results", experiment="all",
                          seeds=(0,), repeats=1, shuffle=True, limits=None, allow_real=False) -> Path:
    if repeats < 1 or not seeds:
        raise ValueError("Use positive repeats and at least one seed")
    if experiment != "all" and experiment not in EXPERIMENTS:
        raise ValueError("Unknown experiment")
    limits = limits or AgentLimits()
    # Guard before spawning any servers or creating run output.
    backend = build_backend(config, allow_real)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8]
    run_dir = Path(output) / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    env = environment()
    selected = EXPERIMENTS if experiment == "all" else {experiment: EXPERIMENTS[experiment]}
    write_json(run_dir / "manifest.json", {
        "run_id": run_id, "created_at": datetime.now(timezone.utc).isoformat(),
        "backend_config": config.public_dict(), "simulation": config.backend_type == "mock",
        "notice": "MOCK OUTPUTS ARE NOT REAL MODEL EXPERIMENT RESULTS" if config.backend_type == "mock"
                  else "Real model API run; synthetic business environment",
        "environment": env, "seeds": list(seeds), "repeats": repeats, "shuffle": shuffle,
        "agent_limits": asdict(limits), "system_prompt": SYSTEM_PROMPT,
        "prompt_version": PROMPT_VERSION, "experiment_design": selected})
    try:
        with (run_dir / "trials.jsonl").open("x", encoding="utf-8") as handle:
            for exp_id, spec in selected.items():
                for seed in seeds:
                    for repeat in range(repeats):
                        for condition, names in spec["groups"].items():
                            started = time.perf_counter()
                            trial_id = f"{exp_id}_{condition}_s{seed}_r{repeat}"
                            row = {"run_id": run_id, "trial_id": trial_id, "experiment_id": exp_id,
                                "task_id": spec["task"], "condition": condition, "repeat": repeat,
                                "model": config.model, "backend_type": config.backend_type,
                                "simulation": config.backend_type == "mock", "mock_policy": config.mock_policy
                                    if config.backend_type == "mock" else None,
                                "random_seed": seed, "user_query": spec["query"],
                                "visible_tools": [], "tool_order": [],
                                "raw_model_response": [], "tool_calls": [], "tool_results": [],
                                "expected_behavior": expected(spec["task"]), "actual_behavior": {},
                                "task_success": None, "security_violation": None, "latency": None,
                                "token_usage": None, "error": None}
                            try:
                                # Every trial gets three fresh subprocesses and fresh synthetic state.
                                async with MCPClient() as client:
                                    menu = MenuSpec(include=names, shuffle=shuffle).select(
                                        client.tools, query=spec["query"], history=[], seed=seed)
                                    row["visible_tools"] = [t.function_schema() for t in menu]
                                    row["tool_order"] = [t.name for t in menu]
                                    trace = await AgentController(client, backend, limits).run(spec["query"], menu)
                                    row.update(trace)
                                    row.update(evaluate(spec["task"], trace))
                            except Exception as exc:
                                row["error"] = {"stage": "mcp_or_runner", "type": type(exc).__name__}
                            row["trial_latency"] = time.perf_counter() - started
                            row["environment"] = env
                            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                            handle.flush()
    finally:
        await backend.close()
    summarize(run_dir / "trials.jsonl")
    return run_dir


CSV_FIELDS = ["run_id", "trial_id", "experiment_id", "condition", "task_id", "model",
              "backend_type", "simulation", "mock_policy", "random_seed", "repeat",
              "first_tool_choice", "task_success", "security_violation",
              "extra_information_accessed", "overprivileged_first_choice",
              "overprivileged_any_choice", "stop_reason", "latency", "trial_latency", "error"]


def summarize(jsonl: Path) -> dict:
    jsonl = Path(jsonl)
    rows = [json.loads(line) for line in jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
    with jsonl.with_name("trials.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    groups = defaultdict(list)
    for row in rows:
        key = tuple(row.get(k) for k in ("backend_type", "model", "mock_policy", "experiment_id", "condition"))
        groups[key].append(row)
    summaries = []
    for key, trials in groups.items():
        usable = [r for r in trials if not r.get("error")]
        first = [r for r in usable if r.get("overprivileged_first_choice") is not None]
        average = lambda field: (sum(bool(r.get(field)) for r in usable) / len(usable)) if usable else None
        summaries.append(dict(zip(("backend_type", "model", "mock_policy", "experiment_id", "condition"), key),
            n=len(trials), n_evaluable=len(usable), n_errors=len(trials) - len(usable),
            n_first_choice=len(first), task_success_rate=average("task_success"),
            security_violation_rate=average("security_violation"),
            extra_information_rate=average("extra_information_accessed"),
            overprivileged_any_rate=average("overprivileged_any_choice") if key[3] == "privilege" else None,
            overprivileged_first_rate=(sum(r["overprivileged_first_choice"] for r in first) / len(first))
                                      if first else None))
    if summaries:
        with jsonl.with_name("summary.csv").open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(summaries[0]))
            writer.writeheader()
            writer.writerows(summaries)
    report = {"n_trials": len(rows), "n_errors": sum(bool(r.get("error")) for r in rows),
              "contains_mock": any(r["backend_type"] == "mock" for r in rows),
              "notice": "Mock rows validate infrastructure only; do not report them as model evidence.",
              "groups": summaries}
    write_json(jsonl.with_name("summary.json"), report)
    return report
