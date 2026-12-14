"""Post-hoc checks of specific price contradictions, catalogue coverage and URL identity."""
from __future__ import annotations

from collections import Counter
from hashlib import sha1, sha256
from urllib.parse import urlsplit
from urllib.request import urlopen
import csv
import json
import re

from audit import CACHE, PRIMARY, ROOT, file, mcp_observations, norm, price, reference, text, write

BROWSER_REV = "1aaef63d737308144f13b32e37ab5dbc3688d070"
BROWSER_REPO = "wbsg-uni-mannheim/BrowserGym"
TASK_PATH = "browsergym/webmall/src/browsergym/webmall/task_sets.json"
CHECKS = {
    "P07": ["3/1014", "1/1546"],
    "S01": ["2/5374", "1/1962", "4/1434", "3/1201"],
    "S06": ["4/1317", "3/1115", "4/1315"],
    "S08": ["3/1681", "2/3348"],
    "V03": ["3/2569", "3/1044", "3/1468"],
    "V05": ["3/3113", "4/3165", "4/3183", "1/1883", "1/1769"],
    "V06": ["4/1345", "4/1368", "1/1886"],
}


def browser_reference():
    main_tree = json.loads((CACHE / "webmall-tree.json").read_bytes())
    assert next(x["sha"] for x in main_tree["tree"] if x["path"] == "Browsergym") == BROWSER_REV
    tree_file = CACHE / "browsergym-tree.json"
    if not tree_file.exists():
        url = f"https://api.github.com/repos/{BROWSER_REPO}/git/trees/{BROWSER_REV}?recursive=1"
        tree_file.write_bytes(urlopen(url, timeout=30).read())
    tree = json.loads(tree_file.read_bytes())
    assert tree["sha"] == BROWSER_REV
    digest = next(x["sha"] for x in tree["tree"] if x["path"] == TASK_PATH)
    path = CACHE / "browsergym-tasks.json"
    if not path.exists():
        url = f"https://raw.githubusercontent.com/{BROWSER_REPO}/{BROWSER_REV}/{TASK_PATH}"
        path.write_bytes(urlopen(url, timeout=30).read())
    raw = path.read_bytes()
    assert sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() == digest
    ref = {r["request"]:r for r in reference().values()}
    assert len(ref) == 26
    aligned = []
    for section in json.loads(raw):
        for task in section["tasks"]:
            if text(task["task"]) in ref:
                row = ref[text(task["task"])]
                assert row["request"] == text(task["task"])
                assert row["gold"] == sorted(set(map(norm, task["correct_answer"]["answers"])))
                aligned.append(row["id"])
    assert len(set(aligned)) == len(aligned) == 26
    return {"commit": BROWSER_REV, "path": TASK_PATH, "sha256": sha256(raw).hexdigest(),
            "same_request_and_gold": len(aligned)}


def catalogue():
    inventory = {}
    for path in sorted((CACHE / "product_data").glob("webmall_*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                key = f"{path.stem[-1]}/{row['ID']}"
                assert row["Published"] == row["In stock?"] == "1" and row["Visibility in catalog"] == "visible"
                inventory[key] = {
                    "name":row["Name"], "category":row["Categories"],
                    "cents":price(row["Sale price"] or row["Regular price"]),
                    "body":row["Description"] + " " + row["Short description"],
                }
    assert len(inventory) == 4423
    return inventory


def check_candidates(rows):
    inv = catalogue()
    result = {}
    ref = reference()
    primary = {ref[t["task_id"]]["id"]: t for t in json.loads(file(PRIMARY).read_bytes())["results"]
               if t["task_id"] in ref}
    for key, ids in CHECKS.items():
        found = {}
        for item in mcp_observations(primary[key], "mcp"):
            found.setdefault(item["source"], item)
        audit = []
        for sku in ids:
            record = {k:v for k,v in inv[sku].items() if k != "body"}
            evidence = found.get(sku)
            if evidence:
                assert evidence["cents"] == record["cents"]
                record.update({k:evidence[k] for k in ["url", "call", "rank"]})
                record["description_length"] = len(evidence["description"])
                record["normalized_title_check"] = record["name"] == evidence["title"]
                record["support_in_return"] = {term: bool(re.search(pattern, evidence["description"], re.I))
                                               for term, pattern in [
                                                   ("650W", r"\b650\s*Watts?\b"), ("AM4",r"\bAM4\b"),
                                                   ("180 Hz", r"\b180\s*Hz\b"), ("1 ms",r"\b1\s*ms\b")]}
            record["sku"] = sku
            record["visible_to_primary"] = bool(evidence)
            audit.append(record)
        result[key] = audit
    requested = re.compile(r"\bprime[\s-]*b650[\s-]*a\b",re.I)
    tokens = re.compile(r"(?<!\d)(\d{3,4})\s*w(?:atts?)?(?![a-z])",re.I)
    exact_matches = []
    low_price_high_watts = []
    for key, record in inv.items():
        body = record["name"] + " " + record["body"]
        if requested.search(body):
            exact_matches.append(key)
        if record["cents"] is not None and record["cents"] <= 3015 and any(int(n)>550 for n in tokens.findall(body)):
            low_price_high_watts.append((key, record["name"], record["cents"], record["category"]))
    all_prices = Counter("missing" if x["cents"] is None else "zero" if not x["cents"] else "positive" for x in inv.values())
    main = {row["id"]:row for row in rows if row["run"] == PRIMARY}
    link = main["S06"]["final"][0]
    same_slug = [i for i in mcp_observations(primary["S06"],"mcp")
                 if urlsplit(i["url"]).path == urlsplit(link).path]
    assert len(same_slug) == 1 and same_slug[0]["source"] == "4/1317"
    return {"inspected": result, "inventory_total": len(inv), "inventory_price": all_prices,
            "P07_PRIME_B650_A_text_match": exact_matches,
            "S08_wattage_text_match_at_or_below_3015": low_price_high_watts,
            "S06_submitted": link, "S06_same_slug": same_slug[0]["url"]}


def summarize_tasks(rows):
    groups = {}
    for t in rows:
        groups.setdefault(t["id"], []).append(t)
    failures = []
    by_task = {}
    for key, group in groups.items():
        primary = next(r for r in group if r["run"] == PRIMARY)
        valid = [r for r in group if r["status"] != "error"]
        visible = [r for r in group if r["gold_visible"] is not None]
        by_task[key] = {
            "all_archives": len(group), "logged_errors": len(group) - len(valid),
            "exact_all": sum(r["exact"] for r in group),
            "exact_per_logged_gold": sum(r["official_pass"] for r in group),
            "with_receipts": len(visible),
            "all_gold_visible": sum(r["gold_visible"] == r["gold"] for r in visible),
            "same_as_primary_response": sum(r["final"] == primary["final"] for r in valid) if primary["final"] else None}
        if primary["exact"] or primary["status"] == "error":
            continue
        failures.append(key)
    failures = set(failures)
    secondary = [r for r in rows if r["run"] != PRIMARY]
    split = {}
    for label, chosen in (("7 failures", failures), ("18 controls", set(groups)-failures-{"V04"})):
        selected = [r for r in secondary if r["id"] in chosen and r["status"] != "error"]
        split[label] = {"n":len(selected), "exact":sum(r["exact"] for r in selected),
                        "same_gold":sum(r["official_gold_matches"] for r in selected)}
    return {"by_task":by_task, "other_archives_partitioned_by_primary":split}


if __name__ == "__main__":
    rows = json.loads((ROOT / "tasks.json").read_bytes())
    data = {"browsergym":browser_reference(), **check_candidates(rows), **summarize_tasks(rows)}
    write("witnesses.json", data)
    print(data["inventory_price"], data["other_archives_partitioned_by_primary"])
    print(data["P07_PRIME_B650_A_text_match"])
    print(data["S08_wattage_text_match_at_or_below_3015"])
