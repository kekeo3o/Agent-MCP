"""Offline, pinned static audit of two published Amazon SOP-Bench workflows."""

import argparse
import ast
import csv
import hashlib
import io
import json
import os
import re
import tempfile
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen


REVISION = "f6d43858b94cf439854038101bce0eecd3e16eae"
SOURCE_ROOT = Path("src/amazon_sop_bench/benchmarks/data")
HASHES = {
    "order_fulfillment/sop.txt": "8f050a5626f9fdcfa24397f68ff421c31eb7355b0b6d3a0aff0c71211a3a3d19",
    "order_fulfillment/tools.py": "7d78dae50d15ec51b44b8bdfaa0b7cf823848fda8a1a87a4c828ec750367be45",
    "order_fulfillment/test_set_with_outputs.csv": "57ddf5fe11c79457b2bc85cc4aee9814ac3d9e3251bebc28b72542a801962462",
    "customer_service/sop.txt": "cadf1ea145a27efc4a48ad39a9c16ba833d5cd58bbda0c6a426754ea2be420f4",
}


def read_sources(checkout, *, fetch_missing=False):
    sources = {}
    for relative, expected in HASHES.items():
        path = checkout / SOURCE_ROOT / relative
        download = fetch_missing and not path.exists()
        if download:
            url = f"https://raw.githubusercontent.com/amazon-science/SOP-Bench/{REVISION}/{SOURCE_ROOT.as_posix()}/{relative}"
            with urlopen(Request(url, headers={"User-Agent": "sop-workflow-source-audit/1"}), timeout=30) as response:
                source = response.read()
        else:
            source = path.read_bytes()
        if hashlib.sha256(source).hexdigest() != expected:
            raise ValueError(f"Source hash mismatch: {relative}")
        if download:
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
                temp_path = Path(temp.name)
            try:
                temp_path.write_bytes(source)
                os.replace(temp_path, path)
            finally:
                temp_path.unlink(missing_ok=True)
        sources[relative] = source.decode("utf-8-sig")
    return sources


def audit(checkout, *, fetch_missing=False):
    sources = read_sources(checkout, fetch_missing=fetch_missing)
    procedure = sources["order_fulfillment/sop.txt"]
    customer_service = sources["customer_service/sop.txt"]
    orders = list(csv.DictReader(io.StringIO(sources["order_fulfillment/test_set_with_outputs.csv"])))
    manager = next(node for node in ast.parse(sources["order_fulfillment/tools.py"]).body
                   if isinstance(node, ast.ClassDef) and node.name == "OrderFulfillmentManager")
    tables = {node.targets[0].id: node.value for node in manager.body if isinstance(node, ast.Assign)}
    customers = ast.literal_eval(tables["CUSTOMER_DB"])
    methods = {node.name: node for node in manager.body if isinstance(node, ast.FunctionDef)}
    decision = methods["make_fulfillment_decision"]
    blocked_case = next(node for node in decision.body if isinstance(node, ast.If))
    blocked_result = ast.literal_eval(blocked_case.body[0].value)
    blocked_customers = {key for key, value in customers.items() if value["status"] == "blocked"}
    blocked_orders = [row for row in orders if row["customer_id"] in blocked_customers]
    reject_orders = [row["order_id"] for row in orders if row["expected_output"] == "reject"]

    conditions = [node.test for node in ast.walk(decision) if isinstance(node, ast.If)]
    predicate_variables = sorted({node.id for condition in conditions for node in ast.walk(condition)
                                  if isinstance(node, ast.Name)})
    cost_uses = sorted({node.lineno for node in ast.walk(decision) if isinstance(node, ast.Name)
                        and node.id == "shipping_cost" and isinstance(node.ctx, ast.Load)})
    cost_return_decisions = []
    for node in ast.walk(decision):
        if isinstance(node, ast.Return) and isinstance(node.value, ast.Dict):
            fields = {key.value: value for key, value in zip(node.value.keys, node.value.values)}
            if "shipping_cost" in fields:
                cost_return_decisions.append(ast.literal_eval(fields["decision"]))

    required = re.findall(r"^- Tool: (\w+)$", procedure, re.MULTILINE)
    output_section = procedure.partition("OUTPUT FORMAT:")[2].partition("IMPORTANT:")[0]
    selected_fields = re.findall(r"</(\w+)>", output_section)
    outage_lines = [i for i, line in enumerate(customer_service.splitlines(), 1)
                    if "You may conclude diagnostics at this point" in line and "If no outage exists" in line]
    # These checks also guard the reading of the natural-language obligations.
    if len(required) != 4 or "You MUST complete all 4 steps" not in procedure:
        raise ValueError("Mandatory procedure not verified")
    if ast.unparse(blocked_case.test) != "customer_status == 'blocked'" or blocked_result["decision"] != "reject":
        raise ValueError("Unexpected priority branch")
    if not outage_lines or selected_fields != ["final_decision"]:
        raise ValueError("Output contract or optional diagnostic stop not found")

    return {
        "mode": "offline static source and table audit, no model calls",
        "source_repo": "https://github.com/amazon-science/SOP-Bench",
        "revision": REVISION,
        "source_sha256": HASHES,
        "order": {
            "orders": len(orders),
            "distinct_customers": len({row["customer_id"] for row in orders}),
            "label_counts": dict(sorted(Counter(row["expected_output"] for row in orders).items())),
            "blocked_customer_orders": [row["order_id"] for row in blocked_orders],
            "distinct_blocked_customers_in_orders": len({row["customer_id"] for row in blocked_orders}),
            "gold_reject_orders": reject_orders,
            "required_calls": required,
            "sop_final_output_tags": selected_fields,
            "blocked_decision_fields": sorted(blocked_result),
            "blocked_return_decision": blocked_result["decision"],
            "decision_branch_predicate_variables": predicate_variables,
            "shipping_cost_value_read_lines_in_decision": cost_uses,
            "full_result_includes_shipping_cost_for": sorted(cost_return_decisions),
        },
        "customer_service": {
            "outage_permits_stopping_diagnostics_at_lines": outage_lines,
            "separate_summary_fields": re.findall(r'^  "(\w+)":', customer_service, re.MULTILINE),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="local SOP-Bench checkout or four-file mirror")
    parser.add_argument("--fetch", action="store_true", help="download missing inputs from the pinned public revision")
    args = parser.parse_args()
    print(json.dumps(audit(args.checkout, fetch_missing=args.fetch), ensure_ascii=False, indent=2))
