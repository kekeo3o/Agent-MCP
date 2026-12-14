"""Read source catalogue exports without running any code from WebMall."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
from pathlib import Path
import csv
import json
from urllib.request import urlopen

from fetch import CACHE, ROOT

REV = "2697d35cdfcfedcf1ade89b7ad86722db8daa8a7"
REPO = "wbsg-uni-mannheim/WebMall"


def source_tree():
    filename = CACHE / "webmall-tree.json"
    if not filename.exists():
        data = urlopen(f"https://api.github.com/repos/{REPO}/git/trees/{REV}?recursive=1", timeout=35).read()
        filename.write_bytes(data)
    tree = json.loads(filename.read_bytes())
    assert tree["sha"] == REV
    return {r["path"]: r for r in tree["tree"] if r["path"].startswith("product_data/")}


def download(key):
    output = CACHE / key
    if not output.exists():
        output.parent.mkdir(exist_ok=True, parents=True)
        url = f"https://raw.githubusercontent.com/{REPO}/{REV}/{key}"
        data = urlopen(url, timeout=45).read()
        output.write_bytes(data)
    else:
        data = output.read_bytes()
    digest = sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    assert digest == source_tree()[key]["sha"]
    return {"size": len(data), "blob": digest, "sha256": sha256(data).hexdigest()}


if __name__ == "__main__":
    paths = source_tree()
    with ThreadPoolExecutor(max_workers=2) as pool:
        files = dict(zip(paths, pool.map(download, paths)))
    (ROOT / "catalog_sources.json").write_text(json.dumps({"commit": REV, "inputs": files},
                                                          indent=2) + "\n", "utf8")
    for key in files:
        with (CACHE / key).open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        print(key, len(rows), list(rows[0])[:28])
