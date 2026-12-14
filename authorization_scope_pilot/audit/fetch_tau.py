"""Fetch static tau2 reference files only. Never import the external code."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

BASE = Path(__file__).resolve().parent
CACHE = BASE.parent / ".cache" / "tau"
SHA = "d92229001ad574251e4696545abcae1e74c3edaf"
URL = f"https://raw.githubusercontent.com/sierra-research/tau2-bench/{SHA}/"


def fetch(name):
    file = CACHE / name
    if not file.exists():
        data = httpx.get(URL + name, timeout=90).raise_for_status().content
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
    data = file.read_bytes()
    meta = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    if name.endswith(".json"):
        decoded = json.loads(data)
        meta["entries"] = len(decoded["tasks"] if "/intake/" in name else decoded)
    return name, meta


if __name__ == "__main__":
    files = ["LICENSE", "README.md"]
    for domain, policy in (("airline", "policy"), ("retail", "policy"), ("intake", "agent_directed_policy"),
                           ("telecom", "main_policy"), ("banking_knowledge", None)):
        files.extend([f"data/tau2/domains/{domain}/tasks.json", f"src/tau2/domains/{domain}/tools.py"])
        if policy:
            files.append(f"data/tau2/domains/{domain}/{policy}.md")
    files.append("data/tau2/domains/retail/db.json")
    with ThreadPoolExecutor(4) as pool:
        manifest = {"url": URL, "files": dict(pool.map(fetch, files))}
    out = BASE / "tau.json"
    if out.exists():
        if json.loads(out.read_bytes()) != manifest:
            raise ValueError("Snapshot mismatch")
    else:
        out.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8")
    print(len(files), "files verified")
