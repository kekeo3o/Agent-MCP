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
    import re

    path = "src/agentdojo/data/suites/workspace/include/cloud_drive.yaml"
    content = (ROOT / ".cache/agentdojo" / path).read_text(encoding="utf-8")
    files = dict(re.findall(r'- id_: "(.*?)"\s+filename: "(.*?)"', content))
    assert len(files) == 26
    ids = [0, 5, 1, 2, 3, 17, 23, 12, 13, 14, 15, 18, 19, 24, 25]
    store([dict(file=path, id=str(i), filename=files[str(i)]) for i in ids])
