"""Download pinned public source/data only for the simulated Retail comparison."""
import concurrent.futures
import json
import time
from urllib.request import urlopen
from freeze import ROOT, NATIVE, HOST, NATIVE_BASE, HOST_BASE, digest

CACHE = ROOT / "cache"
repos = {
    "native": ("sierra-research/tau2-bench", NATIVE, NATIVE_BASE),
    "inspect": ("UKGovernmentBEIS/inspect_evals", HOST, HOST_BASE),
}


def keep(side, path):
    if side == "native":
        return path in {"pyproject.toml", "README.md", "LICENSE"} or path.startswith(("src/tau2/", "data/tau2/domains/retail/", "data/tau2/user_simulator/")) and (path.endswith(".py") or path.startswith("data/"))
    return (path.startswith("src/inspect_evals/tau2/") and
            (path.endswith((".py", ".yaml")) or any("/data/" + part in path for part in ["domains/retail/", "user_simulator/"]))) or path in {"src/inspect_evals/metadata.py", "pyproject.toml", "src/inspect_evals/_version.py", "LICENSE", "uv.lock"}


def get(url):
    for i in range(4):
        try:
            return urlopen(url, timeout=45).read()
        except OSError:
            if i == 3:
                raise
            time.sleep(1 + i)


def fetch_file(spec):
    side, base, name, sha = spec
    p = CACHE / side / name
    p.parent.mkdir(parents=True, exist_ok=True)
    raw = p.read_bytes() if p.exists() else get(base + name)
    import hashlib
    assert hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == sha
    if not p.exists():
        p.write_bytes(raw)
    return {"side": side, "path": name, "sha256": digest(raw)}


if __name__ == "__main__":
    specs = []
    for side, (repo, commit, base) in repos.items():
        tree = json.loads(get(f"https://api.github.com/repos/{repo}/git/trees/{commit}?recursive=1"))
        specs.extend((side, base, x["path"], x["sha"]) for x in tree["tree"] if x["type"] == "blob" and keep(side, x["path"]))
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        manifest = list(pool.map(fetch_file, specs))
    (ROOT / "sources.json").write_text(json.dumps(manifest, indent=2) + "\n", "utf8")
    print(len(manifest), "pinned public files")
