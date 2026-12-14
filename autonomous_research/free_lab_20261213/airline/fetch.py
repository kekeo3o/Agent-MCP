"""Read only official frozen public source files. Validate git object IDs. Do not run vendor code."""
import json
from pathlib import Path
from hashlib import sha1
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "source.json").read_bytes())
CACHE = HERE / ".cache"


def content(i):
    row = MANIFEST["files"][i]
    path = CACHE / Path(row["path"]).name
    if path.exists():
        raw = path.read_bytes()
    else:
        CACHE.mkdir(exist_ok=True)
        url = f"https://raw.githubusercontent.com/sierra-research/tau2-bench/{MANIFEST['commit']}/{row['path']}"
        with urlopen(url, timeout=90) as r:
            raw = r.read(row["size"] + 1)
    assert len(raw) == row["size"] and sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest() == row["sha"]
    if not path.exists():
        path.write_bytes(raw)
    return raw


def data(i):
    return json.loads(content(i))


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        print([len(x) for x in pool.map(content, (5, 6, 7, 0, 1, 2, 3, 4))])
