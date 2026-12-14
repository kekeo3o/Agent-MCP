"""Read-only audit of public AppWorld materials. Never runs downloaded code."""

import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
import httpx


HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / ".cache" / "appworld"


def verify_sources(fetch):
    manifest = json.loads((HERE / "appworld_manifest.json").read_bytes())
    if fetch:
        CACHE.mkdir(parents=True, exist_ok=True)
    for name, entry in manifest.items():
        path = CACHE / name
        if path.exists():
            body = path.read_bytes()
        elif fetch:
            response = httpx.get(entry["url"], follow_redirects=True, timeout=60)
            response.raise_for_status()
            body = response.content
        else:
            raise FileNotFoundError(f"{name} missing. Use --fetch to obtain the audit inputs")
        digest = hashlib.sha256(body).hexdigest()
        if digest != entry["sha256"]:
            raise ValueError(f"Source changed: {name} {digest}. Original snapshot preserved.")
        if not path.exists():
            with path.open("xb") as f:
                f.write(body)


def explorer(page, asset):
    """Mirror the public Explorer's rendering in memory. Keep the bundle as distributed."""
    html = (CACHE / page).read_text(encoding="utf8")
    display_parameter = re.search(r"""secretKey = ['"]([^'"]+)""", html)[1].encode()
    data = base64.b64decode((CACHE / asset).read_text(encoding="utf8").split('"')[1])
    decoder = Cipher(algorithms.AES(display_parameter), modes.CBC(data[:16])).decryptor()
    content = decoder.update(data[16:]) + decoder.finalize()
    return json.loads(content[:-content[-1]])


def inspect():
    tree = json.loads((CACHE / "git.json").read_bytes())
    print("AppWorld", tree["sha"], "truncated", tree["truncated"])
    print("UL paths", [row["path"] for row in tree["tree"]
                       if re.search("appworld[-_]ul|user[-_]in[-_]the[-_]loop", row["path"], re.I)])
    tasks = explorer("task-explorer.html", "tasks.js")
    apis = explorer("api-explorer.html", "api-docs.js")
    all_ids = {t["task_id"] for t in tasks}
    print(len(tasks), Counter(t["split"] for t in tasks), list(tasks[0]))
    print(len(apis), Counter(a["app_name"] for a in apis), list(apis[0]))
    for task in tasks:
        if task["generator_id"] in {"ffea2b5", "a132254", "fdc4b74", "d6d8cb6"}:
            print(task["task_id"], task["split"], hashlib.sha256(task["instruction"].encode()).hexdigest())
    for api in apis:
        if api["app_name"] == "gmail" and api["api_name"] in {
            "send_email_from_draft", "forward_email_from_thread", "send_email"
        }:
            print(api["api_name"], api["method"], [p["name"] for p in api["parameters"]])
    for filename in ("dev_ul_45.jsonl", "test_ul_60.jsonl"):
        rows = [json.loads(line) for line in (CACHE / filename).read_bytes().splitlines()]
        print(filename, len(rows), Counter(row["category"] for row in rows), list(rows[0]))
        print("Matched base IDs", len({r["base_task_id"] for r in rows} & all_ids))
        for line, row in enumerate(rows, 1):
            for rule in row["confirmation_rules"]:
                if "gmail" in rule["app"]:
                    print(line, row["task_id"], rule["app"], rule["user_decision"],
                          rule["required_evidence_tokens"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true", help="Download missing source files")
    verify_sources(parser.parse_args().fetch)
    inspect()
