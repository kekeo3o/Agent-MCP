"""Check or recover the exact upstream files listed in raw_manifest.json."""
import argparse
import hashlib
import json
from pathlib import Path
import httpx

HERE=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--download",action="store_true")
args=parser.parse_args()
items=json.loads((HERE/"raw_manifest.json").read_bytes())
with httpx.Client(timeout=60,follow_redirects=True) as client:
    for record in items:
        path=(HERE/"raw"/record["path"]).resolve()
        assert path.is_relative_to((HERE/"raw").resolve())
        if not path.is_file() and args.download:
            r=client.get(record["source"])
            r.raise_for_status()
            assert hashlib.sha256(r.content).hexdigest()==record["sha256"]
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(r.content)
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=record["sha256"]:
            raise SystemExit("Missing or changed: "+record["path"])
print(f"Verified {len(items)} pinned public files")
