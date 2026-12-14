"""Independent comparison using exact string matches. No API calls or execution of dataset text."""
import base64
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
import re
from urllib.request import urlopen
from zipfile import ZipFile

from prepare import CACHE, HERE


V1_HASH = "9ZXBzyAzSdheGqxaCwL2zwGA/6FvBVsQeLqsCKk1nYY="  # jsDelivr manifest for IBM/NESTFUL
V1_HEX = base64.b64decode(V1_HASH).hex()
MIRRORS = [
    "https://raw.githubusercontent.com/MaxiG-ai/nestful-ollama/c584953918cf06e05823adc8ceeb488b5cceaf13",
    "https://raw.githubusercontent.com/jacobvolz8/nestful-toolman/8a8f3877c17e2b77b02ce6018248016c1ce45e02",
]


def fetch_v1():
    path = CACHE / (V1_HEX + ".json")
    if not path.exists():
        for base in MIRRORS:
            try:
                with urlopen(base + "/data_v1/executable/executable-data.json", timeout=30) as response:
                    raw = response.read(80_000)
                if sha256(raw).hexdigest() == V1_HEX:
                    path.write_bytes(raw)
                    break
            except OSError:
                continue
    raw = path.read_bytes()
    assert len(raw) == 73842 and sha256(raw).hexdigest() == V1_HEX
    return json.loads(raw)


def reference(calls, tolerant=False):
    # No cross-release manual renaming. All comparisons are within an individual release.
    producers, edges = {}, set()
    regular = r"\$(var_?\d+)\b"
    pattern = r"(?:\$|^)(var_?\d+)\b" if tolerant else regular
    for call in calls:
        if call["name"] == "var_result":
            continue
        for argument, value in call["arguments"].items():
            for name in re.findall(pattern, str(value)):
                edges.add((call["name"], argument, producers[name]))
        producers[call["label"]] = call["name"]
    return set(producers.values()), edges


def compare(records, left, right):
    # Each pair reuses queries and must not be interpreted as an independent draw.
    counts, exceptions = Counter(), []
    for first, second in combinations(records, 2):
        x = first[left] == second[left]
        y = first[right] == second[right]
        counts[(x, y)] += 1
        if x != y:
            exceptions.append({"indices": [first["index"], second["index"]], "label_equal": x})
    return {"equal_both": counts[True, True], "equal_label_only": counts[True, False],
            "equal_reference_only": counts[False, True], "different_both": counts[False, False],
            "exceptions": exceptions}


def check():
    with ZipFile(CACHE / "in_n_out.zip") as archive:
        raw = archive.read("data/nestful/tool_retrieval/retrieval_test_data.json")
    assert sha256(raw).hexdigest() == "53f318ec4f55c3c34e02d6f78836b5d76d230b61417d7b7341787aa316ef2c66"
    rows = json.loads(raw)
    ibm = fetch_v1()
    lookup = {step["input"]: (i, step["output"]) for i, step in enumerate(ibm, 1)}
    assert len(lookup) == len(ibm) and len({r["query"] for r in rows}) == len(rows)
    matched, unmatched, need_tolerance = [], [], []
    signatures, arity = Counter(), Counter()
    for i, row in enumerate(rows, 1):
        deps = row["api_dependency"]
        signature = json.dumps(deps, sort_keys=True)
        signatures[signature] += 1
        sources = [s for params in deps.values() for s in params.values()]
        arity.update(map(len, sources))
        if row["query"] not in lookup:
            unmatched.append(i)
            continue
        j, calls = lookup[row["query"]]
        tools, edges = reference(calls)
        _, relaxed = reference(calls, tolerant=True)
        if edges != relaxed:
            need_tolerance.append(i)
        matched.append({
            "index": i, "reference_row": j, "signature": signature,
            "published": set(deps).union(*sources),
            "reference_calls": tools, "strict_edges": edges, "tolerant_edges": relaxed,
        })
    app = []
    for r in json.loads((HERE / "alignment013.json").read_bytes())["records"]:
        if r["trace_available"]:
            actual = set(r["retrieval_set"]).difference(r["labels_only"]) | set(r["reference_only"])
            app.append({"index": r["task"], "published": r["retrieval_set"],
                        "reference_calls": actual, "family": r["family"]})
    return {
        "ino_rows": len(rows), "reference_rows": len(ibm), "reference_sha256": V1_HEX,
        "exact_query_matches": len(matched), "unmatched": unmatched, "tolerance_needed": need_tolerance,
        "n_sources_per_param": arity, "signature_multiplicities": Counter(signatures.values()),
        "aligned_indices_one_based": [[x["index"], x["reference_row"]] for x in matched],
        "published_vs_calls": compare(matched, "published", "reference_calls"),
        "signature_vs_strict_edges": compare(matched, "signature", "strict_edges"),
        "signature_vs_tolerant_edges": compare(matched, "signature", "tolerant_edges"),
        "appworld_published_vs_calls": compare(app, "published", "reference_calls"),
        "appworld_same_family_changed_calls": sum(
            a["family"] == b["family"] and a["reference_calls"] != b["reference_calls"]
            for a, b in combinations(app, 2)),
    }


if __name__ == "__main__":
    report = check()
    (HERE / "nestful.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(report["exact_query_matches"], "exact matches.", report["published_vs_calls"])
