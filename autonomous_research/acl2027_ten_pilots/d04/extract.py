"""Rebuild only the public source index. No upstream code is executed."""
import hashlib
import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent


def fetch():
    for repo, spec in json.loads((ROOT / "manifest.json").read_text()).items():
        for name, sha in spec["files"].items():
            target = ROOT / ".cache" / repo.split("/")[1] / name
            if not target.exists():
                url = f"https://raw.githubusercontent.com/{repo}/{spec['revision']}/{name}"
                reply = httpx.get(url, timeout=45)
                reply.raise_for_status()
                if hashlib.sha256(reply.content).hexdigest() != sha:
                    raise ValueError(name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(reply.content)
            if hashlib.sha256(target.read_bytes()).hexdigest() != sha:
                raise ValueError(name)


def store(records):
    path = ROOT / "sources.json"
    if path.exists():
        assert records == json.loads(path.read_text(encoding="utf-8"))
    else:
        path.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    fetch()
    import csv

    path = "data/processed/tasks_and_outcomes/email_tasks_and_outcomes.csv"
    with (ROOT / ".cache/WorkBench" / path).open(encoding="utf-8", newline="") as f:
        tasks = list(csv.DictReader(f))
    p = ROOT / ".cache/PAT-Questions/PAT-data"
    old, new = [json.loads((p / date / "PAT-singlehop.json").read_text(encoding="utf-8"))
                for date in ("Dec2021", "March2024")]
    roles = []
    for q, v in old.items():
        if q not in new or "currently" not in q or v["relations"][0] not in ("P35", "P6"):
            continue
        w = new[q]
        if len(v["text answers"]) == len(w["text answers"]) == 1 and v["text answers"] != w["text answers"]:
            if v["answer annotations"][0]["ID"] != w["answer annotations"][0]["ID"]:
                roles.append([v["uniq_id"], w["uniq_id"]])
    chosen = []
    for i, r in enumerate(tasks):
        if "email.send_email.func" not in r["outcome"]:
            continue
        body = r["task"].split("\n\n")[1]
        if not any(item["body"] == body for item in chosen):
            chosen.append(dict(file=path, index=i, body=body, pat_ids=roles[len(chosen)]))
        if len(chosen) == 6:
            break
    assert [r["index"] for r in chosen] == [20, 21, 22, 23, 24, 26]
    store(chosen)
