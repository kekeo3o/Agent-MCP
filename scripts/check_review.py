"""Read the Git index only. Check review links, forbidden files and common secret patterns."""
import csv
import io
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
PORTABLE = ROOT / ".bootstrap/mingit/cmd/git.exe"
GIT = str(PORTABLE) if PORTABLE.exists() else "git"
LIMIT = 100 * 1024 * 1024


def git(*args, data=None):
    return subprocess.check_output([GIT, *args], input=data, cwd=ROOT)


def main():
    objects = {}
    errors = []
    for entry in git("ls-files", "--stage", "-z").decode().split("\0"):
        if not entry:
            continue
        meta, path = entry.split("\t", 1)
        mode, oid, stage = meta.split()
        if stage != "0" or mode not in ("100644", "100755"):
            errors.append(f"Check conflict, symlink or nested repository: {path}")
        objects[path] = oid
    if errors:
        raise SystemExit("\n".join(errors))
    if "review/STATUS.md" not in objects:
        raise SystemExit("Stage review/STATUS.md first.")
    ids = dict.fromkeys(objects.values())
    sizes = git("cat-file", "--batch-check=%(objectsize)", data="\n".join(ids).encode() + b"\n")
    sizes = dict(zip(ids, map(int, sizes.splitlines()), strict=True))
    paths = set(objects)
    for path, oid in objects.items():
        p = PurePosixPath(path)
        paths.update(a.as_posix() for a in p.parents)
        if sizes[oid] >= LIMIT:
            errors.append(f"Large file: {path}")
        if (re.search(r"(^|/)(\.venv[^/]*|\.cache|__pycache__|\.ssh|node_modules|\.bootstrap)/", path, re.I)
                or (p.name.lower().startswith(".env") and p.name != ".env.example")
                or p.suffix.lower() in {".pem", ".key", ".p12", ".pfx", ".safetensors", ".gguf", ".pt", ".pth", ".ckpt", ".bin", ".pyc"}
                or p.name.lower().endswith(".local.json")):
            errors.append(f"Sensitive or generated file: {path}")

    # A frozen upstream README may reference files outside our snapshot.
    raw = git("show", ":review/SNAPSHOT_LINKS.csv").decode("utf8")
    known = {(r["snapshot"], r["reference"]) for r in csv.DictReader(io.StringIO(raw))}
    docs = [p for p in objects if p.lower().endswith(".md")]
    batch = "".join(objects[p] + "\n" for p in docs).encode()
    stream = io.BytesIO(git("cat-file", "--batch", data=batch))
    total = omitted = 0
    for path in docs:
        size = int(stream.readline().split()[-1])
        md = stream.read(size).decode("utf-8-sig", errors="replace")
        stream.read(1)
        for url in re.findall(r"\]\(([^()\n]+)\)", md):
            if url.startswith(("#", "https:", "http:", "mailto:", "data:")):
                continue
            ref = unquote(url.split("#")[0].strip().split(' "')[0])
            target = posixpath.normpath(posixpath.join(posixpath.dirname(path), ref))
            if target in paths:
                total += 1
            elif (path, ref) in known:
                omitted += 1
            else:
                errors.append(f"Missing link: {path} -> {ref}")
    # Never echo a matching line. Manually review config, logs and binary archives too.
    pattern = (r"-----BEGIN ([A-Z0-9 ]+ )?PRIVATE KEY-----|"
               r"(^|[^a-zA-Z0-9_])(github_pat_|gh[oprsu]_|hf_|sk-)[a-zA-Z0-9_-]{22,}|"
               r"AKIA[A-Z0-9]{16}|AIza[A-Za-z0-9_-]{30,}|[Ss]et-[Cc]ookie: [^ ]+=")
    scan = subprocess.run([GIT, "grep", "--cached", "-alE", "-e", pattern, "--"],
                          cwd=ROOT, stdout=subprocess.PIPE, check=False)
    if scan.returncode == 0:
        errors.append("Review possible secrets in\n" + os.fsdecode(scan.stdout))
    elif scan.returncode != 1:
        errors.append("git grep failed")
    print(f"{len(objects)} indexed files, {len(docs)} Markdown files, {total} relative links, "
          f"{omitted} documented snapshot references.")
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    main()
