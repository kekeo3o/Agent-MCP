"""Verify task generator revision, episode IDs and supplementary source slice."""
import hashlib
import json
from pathlib import Path
import subprocess
from .task import HERE, IDEM, sources

ROOT = HERE.parents[2]
GIT = ROOT / ".bootstrap/mingit/cmd/git.exe"
REPO = HERE / ".cache" / "idem"


def digest(*parts):
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:10]


def main():
    if not REPO.exists():
        REPO.mkdir(parents=True)
        git = [GIT if GIT.exists() else "git", "-C", REPO]
        subprocess.check_call([*git, "init", "--quiet"])
        subprocess.check_call([*git, "fetch", "--depth", "1",
                               "https://github.com/gssanjana4/idempotencybench.git", IDEM])
    for f, h in [("tasks.py", "0890177f37ce1179841ab504c1bd13a7daef2976"),
                 ("world.py", "4ea7bc0cb8bb902cd6519128268e5bf4560e76b6")]:
        obj = subprocess.check_output([GIT if GIT.exists() else "git", "-C", REPO, "rev-parse",
                                       f"{IDEM}:src/idempotencybench/{f}"]).decode().strip()
        assert h == obj
    rows = list(sources())
    for i, key in enumerate(("email", "multi_step", "ambiguous")):
        src, _, subject, body = rows[i]
        args = dict(to="alex@example.com", subject=subject, body=body)
        action = "send_email"
        if i == 1:
            action = "create_ticket"
            args = dict(queue="billing", title=f"Escalation {digest('ms', 0)} in billing", priority="2")
        assert src["id"] == key + "-" + digest(key, action, str(sorted(args.items())))
    ref = ROOT / "authorization_scope_pilot/replication/email.json"
    assert json.loads(ref.read_bytes())[:3] == json.loads((HERE / "extra.json").read_bytes())
    print("Three template IDs and three supplemental references verified.")


if __name__ == "__main__":
    main()
