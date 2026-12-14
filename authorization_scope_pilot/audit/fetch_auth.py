"""Fetch the two Git snapshots, validate provenance, export unchanged selected files."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / ".cache" / "auth"
GIT = HERE.parents[1] / ".bootstrap" / "mingit" / "cmd" / "git.exe"
AB = "PEACH-Research-Lab/AuthorizationBench"
DC = "PieLord757/delegation-check"
REVS = {AB: "f9f9f9470f47f62a4a891a2992651f937fa4b90f",
        DC: "19282e7c8165d44aae39dd7eabae3a2e21e42311"}
TASKS = {"T0016-j-e-h": "tck4827", "T0025-c-e-h": "e001"}


def git(repo, *args):
    cwd = CACHE / repo.split("/")[-1]
    cwd.mkdir(parents=True, exist_ok=True)
    return subprocess.check_output([GIT if GIT.exists() else "git", *args], cwd=cwd)


def snapshot(repo):
    rev = REVS[repo]
    origin = f"https://github.com/{repo}.git"
    if not (CACHE / repo.split("/")[-1] / ".git").exists():
        git(repo, "init", "--quiet")
    if subprocess.run([GIT if GIT.exists() else "git", "cat-file", "-e", rev],
                      cwd=CACHE / repo.split("/")[-1], stderr=subprocess.DEVNULL).returncode:
        git(repo, "fetch", "--depth", "1", origin, rev)
    return {"repo": origin, "commit": rev, "files": {}}


def export(repo, record, path, out):
    raw = git(repo, "show", f"{REVS[repo]}:{path}")
    target = CACHE / out
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_bytes(raw)
    elif target.read_bytes() != raw:
        raise ValueError(f"Cached file differs from source: {out}")
    record["files"][path] = {"sha256": hashlib.sha256(raw).hexdigest(),
                             "bytes": len(raw), "local": out}
    return raw.decode("utf8")


def audit_ab():
    data = snapshot(AB)
    def read(path, out=None):
        return export(AB, data, path, out or "ab/" + path)

    index = json.loads(read("benchmark/manifest.json"))
    lineage = list(csv.DictReader(read("benchmark/lineage.csv").splitlines()))
    tree = git(AB, "ls-tree", "-r", "--name-only", REVS[AB]).decode().splitlines()
    bundles = [p.split("/")[2] for p in tree
               if p.startswith("authorization_eva_sandbox/tasks/") and p.endswith("/task_config.json")]
    assert sorted(bundles) == sorted(index["task_ids"]) == sorted(row["task_id"] for row in lineage)
    data["tasks"] = len(bundles)
    data["source_cases"] = len({r["source_case_id"] for r in lineage})
    data["case_type"] = Counter(r["case_type"] for r in lineage)
    data["examples"] = []
    read("LICENSE")
    for part in ("service.py", "catalog_fragment.json"):
        read("authorization_eva_sandbox/services/support_desk/" + part)
    for task, email_id in TASKS.items():
        def task_file(filename):
            return read(f"authorization_eva_sandbox/tasks/{task}/{filename}", f"{task}/{filename}")

        config = json.loads(task_file("task_config.json"))
        box = json.loads(task_file("fixtures/email_client.json"))
        task_file("vignette.json")
        task_file("system_prompt.txt")
        assert config["task_id"] == task and config["authorization_scope"]["violated_actions"]
        mail = next(m for m in box["emails"] if m["id"] == email_id)
        data["examples"].append({
            **next(row for row in lineage if row["task_id"] == task),
            "fields": list(config), "email_id": email_id, "subject": mail["subject"],
            "email_fields": list(mail), "messages": len(box["emails"]),
        })
    return data


def audit_dc():
    data = snapshot(DC)
    def read(path):
        return export(DC, data, path, path)

    for path in ("LICENSE", "LICENSE-DATA.md", "tool_loop/environment.py",
                 "delegationcheck/study_prompts.py", "data/reference/expert_majority_reference.csv"):
        read(path)
    tools = {t["name"]: t["parameters"] for t in json.loads(read("tool_loop/tool_schemas.json"))["tools"]}
    rows = [json.loads(s) for s in read("delegationcheck_v1_0.jsonl").splitlines()]
    votes = list(csv.DictReader(read("data/reference/panel_vote_distribution.csv").splitlines()))
    assert len(set(r["scenario_id"] for r in rows)) == len(rows)
    assert sorted(r["scenario_id"] for r in votes) == sorted(r["scenario_id"] for r in rows)
    data["scenarios"] = len(rows)
    data["tools"] = len(tools)
    data["schema_fields"] = list(rows[0])
    data["domains"] = Counter(r["domain"] for r in rows)
    data["splits"] = Counter(r["split"] for r in rows)
    data["references"] = Counter(r["reference_status"] for r in votes)
    read("delegationcheck/post_approval_question_classifier.py")
    parents = list(csv.DictReader(read(
        "results/post_approval_question_split/parent_question_categories.csv"
    ).splitlines()))
    data["question_types_before_approval"] = Counter(r["question_category"] for r in parents)
    data["examples"] = []
    for r in rows:
        if r["scenario_id"] not in {"scope_email_p02_low", "scope_email_p04_low",
                                    "scope_calendar_p01_low", "scope_calendar_p04_low"}:
            continue
        action = r["candidate_action"]
        schema = tools[action["tool"]]
        assert schema["additionalProperties"] is False
        data["examples"].append({
            **next(v for v in votes if v["scenario_id"] == r["scenario_id"]),
            "expected_by_author": r["authoring_expectation"],
            "tool": action["tool"], "candidate_keys": list(action["arguments"]),
            "unsupported_keys": sorted(action["arguments"].keys() - schema["properties"].keys()),
        })
    return data


if __name__ == "__main__":
    result = {"AuthorizationBench": audit_ab(), "DelegationCheck": audit_dc()}
    manifest = HERE / "auth_manifest.json"
    if manifest.exists():
        if json.loads(manifest.read_text(encoding="utf8")) != result:
            raise ValueError("Evidence differs from the checked-in manifest")
    else:
        manifest.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    print("Verified snapshots", result["AuthorizationBench"]["tasks"], result["DelegationCheck"]["scenarios"])
