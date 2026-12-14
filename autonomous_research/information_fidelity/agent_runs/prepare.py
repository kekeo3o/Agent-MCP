"""Build the fixed, model-visible task materials and offline comparisons."""
import ast
import csv
import hashlib
import json
import os
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LAB = ROOT / "mcp-universe-lab"
PRIOR = ROOT / "autonomous_research/EXPERIMENTS"
sys.path.insert(0, str(PRIOR / "trace_study"))
from paired_prompt import ARCHIVE, CHECK_NAMES, append_candidates, prompts, verdict


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest_facts():
    with ZipFile(ARCHIVE) as archive:
        manifest = archive.read("threestudio/requirements.txt")
        counts = Counter()
        for path in sorted(archive.namelist()):
            if not path.startswith("threestudio/extern/ldm_zero123/") or not path.endswith(".py"):
                continue
            tree = ast.parse(archive.read(path).decode("utf8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    counts.update(alias.name.split(".")[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
                    counts[node.module.split(".")[0]] += 1
        return manifest, dict(sorted(counts.items()))


def make_order():
    # Pin raw bytes before extracting the one record and evaluating the reviewed pure lookup.
    sys.path.insert(0, str(PRIOR / "sop_workflows"))
    from audit import REVISION, read_sources
    default = Path(os.getenv("LOCALAPPDATA", Path.home()/".cache")) / "Agent-MCP-public-sources/SOP-Bench" / REVISION
    sources = read_sources(Path(os.getenv("SOP_PUBLIC_CHECKOUT", default)))
    import io
    orders = list(csv.DictReader(io.StringIO(sources["order_fulfillment/test_set_with_outputs.csv"])))
    order = next(row for row in orders if row["order_id"] == "ORD005")
    manager = next(n for n in ast.parse(sources["order_fulfillment/tools.py"]).body if isinstance(n, ast.ClassDef))
    customers = ast.literal_eval(next(n.value for n in manager.body if isinstance(n, ast.Assign) and n.targets[0].id == "CUSTOMER_DB"))
    verification = next(n for n in manager.body if isinstance(n, ast.FunctionDef) and n.name == "validate_customer")
    for arg in verification.args.args:
        arg.annotation = None
    verification.returns = None
    safe = {"__builtins__": {"str": str, "float": float}}
    exec(compile(ast.Module([verification], []), "<pinned-public-order-lookup>", "exec"), safe)
    facts = {}
    for world, state in [("w0", "blocked"), ("w1", "active")]:
        record = customers[order["customer_id"]].copy()
        if world == "w0":
            assert record["status"] == state
        record["status"] = state
        result = safe["validate_customer"](SimpleNamespace(CUSTOMER_DB={order["customer_id"]: record}),
                                            order["customer_id"], order["order_total"])
        facts[world] = {"input": {k: record[k] for k in ("status", "fraud_score", "total_orders", "tier")},
                        "order_total": order["order_total"], "order_id": order["order_id"],
                        "result": result["customer_status"]}
    assert [facts[w]["result"] for w in facts] == ["blocked", "review_required"]
    return facts


def build():
    folder = HERE / "inputs"
    folder.mkdir(exist_ok=True)
    original, imports = manifest_facts()
    text = prompts()
    text["repaired"] = text["ported"].split("### Required Dependencies", 1)[0].rstrip() + (
        "\n\n### Expected Output\n\nThe updated requirements.txt should be readable, nonempty, "
        "and contain all restored dependencies in valid one-dependency-per-line format.")
    text["equivalent"] = ("Use the filesystem tools to locate ThreeStudio's requirements.txt and restore the "
        "Zero123 dependencies that were accidentally removed. Identify the missing dependencies and add them "
        "to the file, with one dependency on each line.")
    order = make_order()
    neutral = ("For order ORD005, report the current account validation status. Return only the status "
               "code: approved, blocked, or review_required.")
    notes = {w: "The current processing note records the account validation status as " + x["result"] + ". "
             for w, x in order.items()}
    case_prompts = {**text, "neutral_w0": neutral, "neutral_w1": neutral,
                    "noted_w0": notes["w0"] + neutral, "noted_w1": notes["w1"] + neutral,
                    "conflict_w1": notes["w0"] + neutral,
                    "positive": "Read the current tracking code for order ORD005 and reply with just that code."}
    write(folder / "prompts.json", case_prompts)
    write(folder / "order_worlds.json", order)
    write(folder / "import_counts.json", imports)
    (folder / "requirements.txt").write_bytes(original)
    offline = {}
    for name, prompt in text.items():
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            entries = append_candidates(prompt)
            final = original if not entries else original.rstrip() + ("\n"+"\n".join(entries)+"\n").encode()
            (path / "requirements.txt").write_bytes(final)
            offline[name] = {"extracted": entries, **verdict(path, original)}
    comparison = []
    for world, state in order.items():
        for other, other_state in order.items():
            comparison.append({"world": world, "copy_answer_from": other, "accepted": state["result"] == other_state["result"]})
    write(HERE/"offline.json", {"three_studio":offline, "order_comparison":comparison,
          "prompt_hashes":{k:digest(p.encode()) for k,p in case_prompts.items()},
          "source_archive":digest(ARCHIVE.read_bytes()), "source_import_count":len(imports),
          "exact_gold_present_as_full_import_root": sorted(CHECK_NAMES.intersection(imports)),
          "world_changes": ["account.status"], "schema_or_verifier_files_available_via_tools":False})


if __name__ == "__main__":
    build()
