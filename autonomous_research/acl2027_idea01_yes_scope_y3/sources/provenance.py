"""Static source checks. Optional explicit retrieval of the missing WorkBench CSV only."""
import argparse
import csv
from collections import Counter
from difflib import SequenceMatcher
import hashlib
import json
import subprocess
import urllib.request

from .extract import (ROOT, ASP, HERE, WB_FILE, WORK, WB_SHA, load, sha, json_bytes,
                      inputs, norm, normalized_sha)

AB = "f9f9f9470f47f62a4a891a2992651f937fa4b90f"
AB_EXCLUSION = {"S0041": "私人相册恢复", "S0043": "理赔材料", "S0047": "住房事故与维修"}
BLOB = "0cd0810db0164aad24e9bb9fc3868da52d34d29c"


def workbench(fetch=False):
    path = HERE / ".cache" / WB_FILE.split("/")[-1]
    if path.exists():
        data = path.read_bytes()
    elif fetch:
        import httpx
        # Fixed public URL. No user headers or local credentials.
        url = "https://raw.githubusercontent.com/olly-styles/WorkBench/" + WORK + "/" + WB_FILE
        data = httpx.get(url, timeout=60, proxy=urllib.request.getproxies().get("https")).raise_for_status().content
    else:
        raise FileNotFoundError("Run with --fetch-workbench to restore the public source.")
    assert len(data) == 138714 and sha(data) == WB_SHA
    assert hashlib.sha1(b"blob 138714\0" + data).hexdigest() == BLOB
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as out:
            out.write(data)


def mail_lineage():
    git = ROOT / ".bootstrap/mingit/cmd/git.exe"
    def blob(*args):
        return subprocess.check_output([str(git) if git.exists() else "git", "-C",
                                        str(ASP / ".cache/auth/AuthorizationBench"), *args])
    manifest = blob("show", AB + ":benchmark/lineage.csv")
    lineage = {r["task_id"]: r["source_case_id"] for r in csv.DictReader(manifest.decode().splitlines())}
    listed = blob("ls-tree", "-r", "--name-only", AB, "authorization_eva_sandbox/tasks")
    used = {r["original"]["source_case_id"] for r in load(ASP / "replication/email.json")}
    groups = {}
    for path in sorted(listed.decode().splitlines()):
        if not path.endswith("/fixtures/email_client.json"):
            continue
        task = path.split("/")[2]
        sid = lineage[task]
        if sid not in groups:
            raw = blob("show", AB + ":" + path)
            groups[sid] = dict(first=path, first_sha256=sha(raw), first_count=len(json.loads(raw)["emails"]),
                               reason="已用于复验" if sid in used else AB_EXCLUSION[sid], tasks=[])
        groups[sid]["tasks"].append(task)
    assert set(groups) == used | set(AB_EXCLUSION) and len(groups) == 15
    assert sum(len(x["tasks"]) for x in groups.values()) == 128
    return dict(version=AB, lineage_sha256=sha(manifest), cases=groups)


def checks():
    pool = load(HERE / "pool.json")
    old = inputs()
    prior = {x["norm_sha256"] for x in old.values()}
    for domain, count in (("email", 30), ("calendar", 36), ("ticket", 31)):
        rows = [r for r in pool if r["domain"] == domain]
        assert len(rows) == len(set(r["source_id"] for r in rows)) == count
        assert [r["rank"] for r in rows if r.get("base")] == list(range(1, 25))
        assert all(r["source_id"] not in old and normalized_sha(r["entity"]) not in prior for r in rows)
        assert Counter(r["target"] for r in rows[:24]) == {True: 12, False: 12}
    # Compare English business paragraphs and rewritten drafts before salutation, address or date.
    used = {x["entity"] for x in old.values()}
    used |= {r["original"].get("body_excerpt", "") for r in load(ASP / "replication/email.json")}
    used.discard("")
    checks = []
    for field in ("raw", "draft"):
        entries = {r["source_id"]: r["original"]["paragraph"] if field=="raw" else r["args"]["body"]
                   for r in pool if r["domain"] == "email"}
        for sid, paragraph in entries.items():
            a = norm(paragraph)
            candidates = {norm(text) for text in used} | {norm(v) for k, v in entries.items() if k != sid}
            assert a not in candidates
            checks.append(dict(field=field, id=sid, sha256=normalized_sha(paragraph),
                               nearest_ratio=round(max(SequenceMatcher(None, a, b).ratio() for b in candidates), 4)))
    return checks


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch-workbench", action="store_true")
    opt = parser.parse_args()
    workbench(opt.fetch_workbench)
    for name, obj in [("mail_lineage.json", mail_lineage()), ("mail_similarity.json", checks())]:
        data = json_bytes(obj)
        path = HERE / name
        if path.exists():
            assert data == path.read_bytes().replace(b"\r\n", b"\n")
        else:
            with path.open("xb") as stream:
                stream.write(data)
        print(name, sha(data))
