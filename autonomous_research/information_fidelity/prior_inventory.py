"""Inventory prior authored reports, scripts, records and public trial bundles without changing them."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent
SKIP = {HERE.name, ".cache", ".npm-cache", "__pycache__", "node_modules"}


def main():
    rows = []
    paths = []
    for directory, subdirs, filenames in os.walk(PRIOR):
        subdirs[:] = [name for name in subdirs if name not in SKIP]
        paths.extend(Path(directory) / name for name in filenames)
    for path in sorted(paths):
        rel = path.relative_to(PRIOR)
        if not path.is_file() or any(part in SKIP for part in rel.parts):
            continue
        data = path.read_bytes()
        row = {"path":rel.as_posix(), "bytes":len(data), "sha256":hashlib.sha256(data).hexdigest()}
        if path.suffix in (".md", ".py", ".ps1"):
            lines = data.decode("utf-8-sig", "replace").splitlines()
            row["lines"] = len(lines)
            if path.suffix == ".md" and "cache" not in rel.parts and "data" not in rel.parts:
                row["headings"] = [line for line in lines if line.startswith("# " ) or line.startswith("## ")]
        elif path.suffix == ".json":
            obj = json.loads(data)
            row["entries"] = len(obj) if isinstance(obj, (list,dict)) else 1
            if path.name.startswith("wire") and isinstance(obj,list):
                row["response_codes"] = dict(Counter(str(a.get("status",a.get("status_code"))) for a in obj if isinstance(a,dict)))
        elif path.suffix == ".jsonl":
            row["records"] = sum(1 for line in data.splitlines() if line and json.loads(line) is not None)
        elif path.suffix == ".zip":
            with zipfile.ZipFile(path) as archive:
                row["archive_entries"] = len(archive.infolist())
        rows.append(row)
    (HERE/"prior_inventory.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
    print(len(rows),sum(r["bytes"] for r in rows))


if __name__ == "__main__":
    main()
