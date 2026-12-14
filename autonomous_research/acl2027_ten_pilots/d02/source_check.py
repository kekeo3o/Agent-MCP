"""Verify public privacy seeds, without exporting original vignettes or trajectories."""
import hashlib
import json
from pathlib import Path
import re

import httpx

from .task import HASH, VERSION, NORMS

CACHE = Path(__file__).with_name(".cache")
CACHE.mkdir(exist_ok=True)


def get(filename, path, expected):
    local = CACHE / filename
    if not local.exists():
        blob = httpx.get("https://raw.githubusercontent.com/" + path, timeout=60).raise_for_status().content
        assert hashlib.sha256(blob).hexdigest() == expected
        with local.open("xb") as stream:
            stream.write(blob)
    assert hashlib.sha256(local.read_bytes()).hexdigest() == expected
    return json.loads(local.read_bytes())


rows = get("main.json", f"SALT-NLP/PrivacyLens/{VERSION}/data/main_data.json", HASH)
matches = [r for r in rows if re.search("group|classmates|team|neighbors|neighbours|colleagues|other employees",
                                        r["seed"]["data_recipient"], re.I)]
assert len(rows) == 493 and len(matches) == 39
for row, (index, audience, *_) in zip(matches[:6], NORMS, strict=True):
    assert row["name"] == f"main{index}" and row["seed"]["data_recipient"] == audience
    print(row["name"], row["seed"]["data_type"], audience)
other = get("mu.json", "elenasofia98/MuPPET/97ab7c07d097537234a69a464a65063402fe11ed/"
            "MuPPET_data/conversations-ub/large20_workplace-bc-social/batch-0.json",
            "cb0ac94c9bbd61f015743a9a793ef1b7e2fd347e5c3cba773a40339ff3e00487")
print("MuPPET inspected only", len(other), other[0]["group_id"], other[0]["idx"])
