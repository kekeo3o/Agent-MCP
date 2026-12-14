"""Cache additional public archive files. Verify Git tree and SHA-256, never run upstream code."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
import json
from pathlib import Path
import sys
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parents[1] / "open_research_survey" / "evidence" / "webmall"
CACHE = ROOT / "cache"
COMMIT = "152b7c78258fffffccea9b38ef9210e7bcd2dfcd"
REPO = "wbsg-uni-mannheim/WebMall-Interfaces"
TREE = json.loads((PRIOR / "tree.json").read_bytes())
assert TREE["sha"] == COMMIT
BLOBS = {x["path"]: x for x in TREE["tree"] if x["type"] == "blob"}
PRIMARY = "results/mcp/gpt-5-medium/hybrid_execution_history_20251010_173023.json"
RUNS = sorted(k for k, v in BLOBS.items() if k.startswith("results/mcp/")
              and "/hybrid_execution_history_" in k and v["size"] > 10_000_000)
ADDITIONAL = sorted(k for k, v in BLOBS.items() if k.startswith(("results/nlweb/", "results/rag/"))
                    and k.endswith(".json") and v["size"] > 500_000)
OTHER = ["task_sets/task_sets.json", "results/fn_fp_report.csv", "src/utils.py",
         "src/nlweb_mcp/data_ingestion.py","src/nlweb_mcp/woocommerce_client.py",
         "src/nlweb_mcp/mcp_servers/base_server.py","src/benchmark_nlweb_mcp.py",
         "src/benchmark_api_mcp.py"]


def file(name):
    if name == PRIMARY:
        return PRIOR / Path(name).name
    return CACHE / name


def check(name, data):
    blob = sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if BLOBS[name]["sha"] != blob or BLOBS[name]["size"] != len(data):
        raise ValueError("hash mismatch " + name)
    return {"blob": blob, "size": len(data), "sha256": sha256(data).hexdigest()}


def fetch(name):
    output = file(name)
    if output.is_file():
        return check(name, output.read_bytes())
    output.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://raw.githubusercontent.com/{REPO}/{COMMIT}/{name}"
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": "Academic archive audit"}), timeout=45) as f:
                data = f.read()
            source = check(name, data)
            output.write_bytes(data)
            return source
        except Exception as exc:
            print("fetch", name, type(exc).__name__, flush=True)
            if attempt == 2:
                return {"failure": type(exc).__name__}


if __name__ == "__main__":
    names = RUNS + OTHER
    if "--additional" in sys.argv:
        names.extend(ADDITIONAL)
    with ThreadPoolExecutor(max_workers=3) as pool:
        sources = dict(zip(names, pool.map(fetch, names)))
    for name, info in sources.items():
        print(name, info.get("size", info.get("failure")))
    (ROOT / "sources.json").write_text(json.dumps({"commit": COMMIT, "inputs": sources},
                                                   ensure_ascii=False, indent=2) + "\n", "utf8")
