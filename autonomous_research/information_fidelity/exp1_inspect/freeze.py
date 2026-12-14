"""Freeze Retail task IDs without opening prompts, outputs or adapter reports."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
NATIVE = "377cecff73b873e63430a0acfce00e0eff024855"
HOST = "463b5bd38e1b2c537a9ba771770912e248cc5882"
NATIVE_BASE = f"https://raw.githubusercontent.com/sierra-research/tau2-bench/{NATIVE}/"
HOST_BASE = f"https://raw.githubusercontent.com/UKGovernmentBEIS/inspect_evals/{HOST}/"
SEED = "IF2-20261210"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def freeze():
    sources = {
        "native": NATIVE_BASE + "data/tau2/domains/retail/split_tasks.json",
        "inspect": HOST_BASE + "src/inspect_evals/tau2/data/domains/retail/split_tasks.json",
    }
    ids_by_source = {}
    fingerprints = {}
    for name, url in sources.items():
        raw = urlopen(url, timeout=30).read()
        fingerprints[name] = digest(raw)
        split = json.loads(raw)
        ids_by_source[name] = sorted(str(i) for i in split["test"])
    ids = ["tau2/retail/test/" + s for s in ids_by_source["native"]]
    assert len(ids) == len(set(ids)) and len(ids) >= 18
    ranked = sorted(ids, key=lambda s: digest((SEED + "|" + s).encode("utf8")))
    record = {
        "seed": SEED, "rng": "ascending hex SHA256(UTF8(seed + '|' + full_id))",
        "native_rev": NATIVE, "inspect_rev": HOST, "split_urls": sources,
        "split_sha256": fingerprints, "native_test_full_ids": ids,
        "inspect_test_ids": ids_by_source["inspect"], "selected": ranked[:18],
        "population": "native standard text Retail test; one normalized string id per published split ID",
        "eligibility": "Exclude other domains, training and base pools, solo and user-only roles. Keep every selected ID even if port absent or unavailable; record H. No replacement.",
        "unit": "A comparison of one native task and the Inspect retail task for the same id; normal simulated agent/customer/tool setting; synthetic offline replay only.",
        "sampling_time": "Prior to reading item text, adapter transformations, native/port run results. Browsing before freeze was restricted to framework index, version discovery, directory and split IDs.",
    }
    out = ROOT / "freeze.json"
    rendered = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
    if out.exists() and out.read_text("utf8") != rendered:
        raise ValueError("Frozen manifest differs; stop")
    out.write_text(rendered, encoding="utf8", newline="\n")
    print(len(ids), record["selected"], digest(out.read_bytes()))


if __name__ == "__main__":
    freeze()
