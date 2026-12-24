"""Measure a reviewed Y5 Git delta locally. Never stages, commits, fetches or pushes."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOGS = ROOT.parent / "Agent-MCP-delivery" / "Y5v12"
GIT = [str(ROOT / ".bootstrap/mingit/cmd/git.exe"),
       "-c", "gc.auto=0", "-c", "maintenance.auto=false", "-c", "core.quotepath=false"]
PREFIX = HERE.relative_to(ROOT).as_posix() + "/"
TARGET = "https://github.com/kekeo3o/Agent-MCP.git"
LIMIT = 100 * 1024**2


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def git(*args, data=None):
    return subprocess.check_output([*GIT, *args], input=data, cwd=ROOT)


def line(*args):
    return git(*args).decode().strip()


def amount(n):
    return {"bytes": n, "MiB": round(n / 2**20, 6)}


def directory_bytes(root):
    return sum(f.stat().st_size for f in root.rglob("*") if f.is_file())


def inventory(tree):
    result = {}
    for row in git("ls-tree", "-r", "-z", tree).decode().split("\0"):
        if row:
            meta, name = row.split("\t", 1)
            result[name] = tuple(meta.split())
    return result


def object_info(ids):
    ids = list(dict.fromkeys(ids))
    if not ids:
        return {}
    data = ("\n".join(ids) + "\n").encode()
    rows = git("cat-file", "--batch-check", data=data).decode().splitlines()
    result = {}
    for expected, row in zip(ids, rows, strict=True):
        oid, kind, n = row.split()
        require(oid == expected, "Unexpected Git object order")
        result[oid] = (kind, int(n))
    return result


def delta_objects(tip, exclude):
    # For the index compare tree directly to tree. A commit comparison instead
    # traverses *all* outgoing history, including superseded intermediate objects.
    paths = {}
    for row in git("rev-list", "--objects", tip, "^" + exclude).decode().splitlines():
        oid, _, name = row.partition(" ")
        paths[oid] = name
    info = object_info(paths)
    counts, sizes = Counter(), Counter()
    for kind, n in info.values():
        counts[kind] += 1
        sizes[kind] += n
    top = sorted(info, key=lambda oid: (-info[oid][1], paths[oid], oid))
    summary = dict(
        count=len(paths), **amount(sum(sizes.values())),
        types={k: dict(count=counts[k], **amount(sizes[k])) for k in sorted(counts)},
        largest=[dict(path=paths[i], oid=i, kind=info[i][0], **amount(info[i][1])) for i in top[:10]],
        oversized=[i for i in top if info[i][1] >= LIMIT])
    return summary, {oid for oid, (kind, _) in info.items() if kind == "blob"}


def category(path):
    if "/runs/" in path:
        return "trajectories"
    if "/requests/" in path:
        return "requests"
    if "/journal/" in path or path.endswith((".jsonl", ".log")):
        return "logs"
    if path.endswith(".csv"):
        return "tables"
    if path.endswith(".md"):
        return "reports"
    if path.endswith((".py", ".ps1")):
        return "code"
    return "other"


def embedded_receipts(ids):
    # Count the exact UTF-8 object spans, not a new serialization. They are
    # already part of the trajectory bytes and must not be added a second time.
    decoder = json.JSONDecoder()
    count = size = errors = retries = copies = 0
    for i in range(0, len(ids), 128):
        batch = ids[i:i + 128]
        stream = io.BytesIO(git("cat-file", "--batch", data=("\n".join(batch) + "\n").encode()))
        for oid in batch:
            got, kind, n = stream.readline().decode().split()
            require(got == oid and kind == "blob", "Unexpected trajectory object")
            text = stream.read(int(n)).decode()
            require(stream.read(1) == b"\n", "Invalid blob boundary")
            tr = json.loads(text)
            errors += bool(tr.get("error"))
            retries += bool(tr.get("attempt"))
            copies += sum(isinstance(r, dict) for r in tr.get("api", []))
            receipts = []
            for match in re.finditer(r'(?m)^[ \t]*"receipt":\s*(?=\{)', text):
                value, end = decoder.raw_decode(text, match.end())
                receipts.append(value)
                size += len(text[match.end():end].encode())
            expected = [e["receipt"] for e in tr["events"] if "receipt" in e]
            require(receipts == expected, "Receipt byte spans do not match events")
            count += len(receipts)
    return dict(receipts=dict(count=count, **amount(size)), failed_attempts=errors,
                retry_attempts=retries, embedded_api_copies=copies)


def allowed(path):
    return path.startswith(PREFIX) or path in ("review/STATUS.md", "review/COVERAGE.md")


def staged(head):
    old_tree = line("rev-parse", head + "^{tree}")
    new_tree = line("write-tree")
    old, new = inventory(old_tree), inventory(new_tree)
    names = sorted(path for path in old.keys() | new.keys() if old.get(path) != new.get(path))
    require(names and all(allowed(p) for p in names), "Empty or out-of-scope staged changes")
    require(all(p in new and new[p][:2] in (("100644", "blob"), ("100755", "blob"))
                for p in names), "Deletion, symlink or unexpected file type")
    cached = set(git("diff", "--cached", "--no-renames", "--name-only", "-z", head).decode().split("\0")) - {""}
    unstaged = set(git("diff", "--no-renames", "--name-only", "-z").decode().split("\0")) - {""}
    require(cached == set(names) and not cached & unstaged, "Index changed or contains a partially staged file")
    blobs = {path: new[path][2] for path in names}
    info = object_info(blobs.values())
    sizes = {path: info[oid][1] for path, oid in blobs.items()}
    top = sorted(sizes, key=lambda p: (-sizes[p], p))
    raw = sum(sizes.values())
    existing = {oid for _, kind, oid in old.values() if kind == "blob"}
    fresh = set(blobs.values()) - existing
    delta, blob_ids = delta_objects(new_tree, old_tree)
    require(fresh == blob_ids, "Git tree and blob difference disagree")
    require(max(sizes.values()) < LIMIT, "Oversized object, review before continuing")
    cat = Counter(category(p) for p in names)
    totals = Counter()
    for path, n in sizes.items():
        totals[category(path)] += n
    details = embedded_receipts([oid for path, oid in blobs.items() if category(path) == "trajectories"])
    require(line("write-tree") == new_tree, "Staging changed during measurement")
    return dict(tree=new_tree, head_tree=old_tree, changed_files=len(names), unstaged_excluded=len(unstaged),
                added=sum(p not in old for p in names), replaced=sum(p in old for p in names),
                raw_blobs=amount(raw),
                unique_blobs_new_to_head=dict(count=len(fresh), **amount(sum(info[i][1] for i in fresh))),
                largest_file=dict(path=top[0], **amount(sizes[top[0]])),
                top_files=[dict(path=p, **amount(sizes[p])) for p in top[:10]],
                files_by_kind={k: dict(count=cat[k], **amount(totals[k])) for k in sorted(cat)},
                inside_trajectories_nonadditive=details, objects=delta)


def estimate_pack(head, remote):
    # The binary Git pack stays inside this pipe. Never persist or echo it.
    args = [*GIT, "pack-objects", "--quiet", "--revs", "--stdout"]
    with subprocess.Popen(args, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        proc.stdin.write(f"{head}\n^{remote}\n".encode())
        proc.stdin.close()
        total = 0
        while chunk := proc.stdout.read(1024 * 1024):
            if not total:
                require(chunk[:4] == b"PACK", "Missing pack header")
            total += len(chunk)
        code = proc.wait()
    require(not code and total >= 12, "Cannot estimate outgoing pack")
    return amount(total)


def pending(head, remote, log):
    require(line("rev-parse", "FETCH_HEAD") == remote, "Fetch origin main before checking the push")
    git("merge-base", "--is-ancestor", remote, head)
    commits = line("log", "--reverse", "--format=%H %s", remote + ".." + head).splitlines()
    require(commits, "Nothing to push")
    for commit in commits:
        oid = commit.split()[0]
        names = git("diff-tree", "-m", "--root", "--no-commit-id", "-r", "--no-renames",
                    "--name-only", "-z", oid).decode().split("\0")
        require(all(allowed(p) for p in names if p), "Out-of-scope path in outgoing history")
    git("diff", "--cached", "--quiet", head)
    tree = line("rev-parse", head + "^{tree}")
    reviews = [json.loads(row) for row in log.read_bytes().splitlines()]
    prior = next((r for r in reversed(reviews) if r["stage"] == "before_commit" and r["tree"] == tree), None)
    require(prior is not None, "Commit does not match the reviewed tree")
    delta, _ = delta_objects(head, remote)
    require(not delta["oversized"], "Oversized outgoing object")
    return dict(tree=tree, pending_commits=commits, objects=delta,
                pack_estimate=estimate_pack(head, remote), actual_network_bytes=None,
                before_commit_git_bytes=prior["local"]["git"]["bytes"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["before_commit", "before_push"])
    stage = parser.parse_args().stage
    log = LOGS / "delivery.jsonl"
    require(not log.resolve().is_relative_to(ROOT), "Delivery log must stay outside the checkout")
    require((HERE / "baseline.json").read_bytes() == (LOGS / "baseline.json").read_bytes(),
            "Local and shared baseline mismatch")
    baseline = json.loads((LOGS / "baseline.json").read_bytes())
    require(line("branch", "--show-current") == "main", "Unexpected branch")
    for opt in ([], ["--push"]):
        require(line("remote", "get-url", *opt, "--all", "origin") == TARGET, "Unexpected remote")
    head, remote = (line("rev-parse", ref) for ref in ("HEAD", "origin/main"))
    data = staged(head) if stage == "before_commit" else pending(head, remote, log)
    require(head == line("rev-parse", "HEAD") and remote == line("rev-parse", "origin/main"),
            "History changed during measurement")
    git_size = directory_bytes(ROOT / line("rev-parse", "--git-common-dir"))
    objects = directory_bytes(ROOT / line("rev-parse", "--git-path", "objects"))
    local = dict(git=amount(git_size), objects=amount(objects),
                 starting_objects=amount(baseline["objects"]), object_growth=amount(objects - baseline["objects"]),
                 count_objects=line("count-objects", "-vH"))
    if stage == "before_push":
        local["git_growth_since_before_commit"] = amount(git_size - data.pop("before_commit_git_bytes"))
    report = dict(stage=stage, utc=datetime.now(timezone.utc).isoformat(), head=head, remote=remote,
                  start_head=baseline["head"], start_remote=baseline["remote"], **data, local=local)
    print(stage, flush=True)
    for key, value in report.items():
        print(key, json.dumps(value, ensure_ascii=False) if isinstance(value, (list, dict)) else value)
    print("git count-objects -vH\n" + local["count_objects"], flush=True)
    with log.open("ab") as f:
        f.write((json.dumps(report, ensure_ascii=False) + "\n").encode())
        f.flush()
        os.fsync(f.fileno())


if __name__ == "__main__":
    main()
