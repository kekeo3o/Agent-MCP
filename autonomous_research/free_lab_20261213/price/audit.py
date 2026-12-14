"""Extract task-by-run facts and matched controls from frozen offline archives."""
from __future__ import annotations

import csv
from collections import Counter
from decimal import Decimal, InvalidOperation
from functools import lru_cache
import hashlib
import html
import json
import re
import unicodedata

from catalog import source_tree, download
from fetch import PRIMARY, RUNS, ADDITIONAL, ROOT, CACHE, check, file
from rules import Item, decisions

FIELDS = {
    "search_products": ("results", "ID", "label", "priceInfo.current", "addresses.selfLink", "desc.longVersion"),
    "find_items_techtalk": ("catalog_entries", "catalog_entry_id", "merchandise_title", "financial_details.cost_amount", "direct_link", "content_sections.detailed_info"),
    "query_stock": ("warehouse_catalog", "warehouse_sku_code", "merchandise_designation", "commercial_data.selling_price", "catalog_reference.storefront_link", "product_overview.full_description"),
    "get_items_by_keyword": ("marketplace_inventory", "catalog_sku_code", "item_designation", "economic_data.purchase_cost", "storefront_reference", "descriptive_content.extended_details"),
}
ABBR = {"Cheapest_Product": "P", "Cheapest_Best_Fit_Specific": "S", "Cheapest_Best_Fit_Vague": "V"}


def clean(s):
    return " ".join(re.sub(r"<[^>]*>", " ", html.unescape(s or "")).split())


def text(s):
    return " ".join(s.replace(r"\n", "\n").replace("<task>", "").replace("</task>", "").split())


def norm(url):
    return re.sub(r"\{\{URL_(\d)\}\}", r"https://webmall-\1.informatik.uni-mannheim.de", url).rstrip("/").lower()


def price(raw):
    if raw is None or str(raw).strip() == "":
        return None
    try:
        cents = Decimal(str(raw).replace(",", ".")) * 100
    except InvalidOperation:
        return None
    if cents != int(cents):
        return None
    return int(cents)


def field(obj, path):
    for key in path.split("."):
        obj = obj.get(key)
        if obj is None:
            return None
    return obj


def export():
    data = {}
    for path in source_tree():
        download(path)
        store = int(path[-5])
        with (CACHE / path).open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                key = f"{store}/{row['ID']}"
                assert key not in data
                data[key] = {"title": row["Name"], "cents": price(row["Sale price"] or row["Regular price"]),
                             "regular": price(row["Regular price"]), "description": clean(row["Description"]),
                             "published": row["Published"], "stock": row["In stock?"]}
    return data


def reference():
    path = "task_sets/task_sets.json"
    data = file(path).read_bytes()
    check(path, data)
    ref = {}
    for section in json.loads(data):
        for t in section["tasks"]:
            if t["category"] not in ABBR:
                continue
            code = ABBR[t["category"]] + t["id"].split("Task")[-1].zfill(2)
            ref[t["id"]] = {"id": code, "request": text(t["task"]),
                            "gold": sorted(set(map(norm, t["correct_answer"]["answers"])))}
    assert len(ref) == 26
    return ref


def mcp_observations(row, role):
    for call_idx, call in enumerate(row.get("tool_calls", []), 1):
        if call["tool_type"] != "search":
            continue
        try:
            obj = json.loads(call["tool_output_raw"])
        except (TypeError, ValueError):
            continue
        if call["tool_name"] == "find_cheap_items":
            assert obj["thrifty_catalog"] == []
            continue
        if role == "nlweb":
            keys = ("offers", "schema_object.identifier", "name", "schema_object.offers.price",
                    "url", "schema_object.description")
        else:
            keys = FIELDS[call["tool_name"]]
        listing, *paths = keys
        for rank, product in enumerate(obj.get(listing) or [], 1):
            sku, title, raw_price, url, description = (field(product, k) for k in paths)
            if isinstance(sku, dict):
                sku = sku.get("value")
            if not url:
                continue
            url = norm(url)
            store = re.search(r"webmall-(\d)", url)
            assert store
            yield {"source": f"{store[1]}/{sku}", "url": url, "title": title or "", "cents": price(raw_price),
                   "call": call_idx, "rank": rank, "description": clean(description)}


def task_results(t, ref, run, catalog):
    role = run.split("/")[1]
    observation = {}
    variants = []
    calls = t.get("tool_calls", t.get("tool_history")) or []
    outcome = t.get("raw_response", t.get("model_response")) or ""
    if not isinstance(outcome, str):
        outcome = json.dumps(outcome, ensure_ascii=False)
    taskspec = ref[t["task_id"]]
    gold = set(taskspec["gold"])
    final = set(map(norm, t.get("evaluation_urls", t.get("parsed_response")) or []))
    logged_gold = set(map(norm, t["correct_model_answers"] + t["missing_urls"]))
    task_text = text(t.get("task", t.get("user_task")))
    official = t["metrics"]["task_completion_rate"]
    if role != "rag":
        for entry in mcp_observations(t, role):
            key = entry["url"]
            if key in observation:
                if (entry['cents'],entry['title']) != (observation[key]['cents'], observation[key]['title']):
                    variants.append(key)
                continue
            observation[key] = entry
    rules = decisions(task_text, [Item(item["url"], item["title"], item["cents"])
                                  for item in observation.values()]) if observation else {}
    found = set(observation)
    marker = t.get({"rag": "rag_exact_url_matches", "mcp": "hybrid_correct_retrieved",
                    "nlweb": "mcp_correct_retrieved"}[role]) or []
    infrastructure = bool(t.get("error_occurred")) or outcome.startswith(("Error:", "AGENT_FAILED"))
    status = "error" if infrastructure else "response"
    if outcome and "?" in outcome and not final and not infrastructure:
        status = "question_mark_no_url"
    if not outcome and not final and not infrastructure:
        status = "no_text"
    info = {
        "id": taskspec["id"], "task_id": t["task_id"], "run": run, "request": task_text,
        "same_wording": task_text == taskspec["request"], "official_gold_matches": logged_gold == gold,
        "gold": sorted(gold), "final": sorted(final), "gold_logged": sorted(logged_gold),
        "exact": final == gold, "official_pass": bool(official), "status": status, "calls": len(calls),
        "observed_unique_urls": len(found) if role != "rag" and calls else None,
        "gold_visible": sorted(gold & found) if found else None,
        "gold_retrieved_upstream": sorted(map(norm,marker)), "zero_prices": sum(i["cents"] == 0 for i in observation.values()),
        "final_not_in_receipts": sorted(final - found) if found else None, "variants": sorted(set(variants)),
        "rules": rules, "rule_pass": {key:set(v)==gold for key,v in rules.items()},
        "valid_prices": sum(i["cents"] is not None for i in observation.values()),
        "catalog_crosscheck": Counter(catalog_status(i, catalog) for i in observation.values()) if role == "mcp" else {},
        "receipt_details": [{k:v for k,v in i.items() if k != "description"}
                            for url,i in observation.items() if url in gold | final]}
    return info


def canonical(value):
    return " ".join(html.unescape(unicodedata.normalize("NFKC", value)).split()).casefold()


def catalog_status(item, catalog):
    entry = catalog.get(item["source"])
    if not entry:
        return "missing_id"
    title = canonical(item["title"]) == canonical(entry["title"])
    amount = item["cents"] == entry["cents"]
    if title and amount:
        return "both"
    return "title_only" if title else "price_only" if amount else "neither"


def controls(rows):
    selected = sorted([r for r in rows if r["run"] == PRIMARY and r["status"] == "response"], key=lambda r:r["id"])
    failures = [r for r in selected if not r["exact"]]
    successes = [r for r in selected if r["exact"]]
    assert (len(failures), len(successes)) == (7, 18)

    def penalty(a, b):
        return (int(a["id"][0] != b["id"][0]), abs(len(a["gold"]) - len(b["gold"])),
                abs(len(a["request"]) - len(b["request"])))

    @lru_cache(None)
    def solve(mask):
        index = mask.bit_count()
        if index == len(failures):
            return (0, 0, 0), ()
        a = failures[index]
        options = []
        for i, b in enumerate(successes):
            if not mask & (1 << i):
                cost, tail = solve(mask | (1 << i))
                options.append((tuple(x + y for x, y in zip(cost, penalty(a,b))), (i,) + tail))
        return min(options)

    solution = solve(0)
    return [{"failure": a["id"], "control": successes[b]["id"], "penalty": penalty(a, successes[b])}
            for a, b in zip(failures, solution[1])]


def summarize(rows):
    summary = {}
    for run in sorted(set(r["run"] for r in rows)):
        subset = [r for r in rows if r["run"] == run]
        comparable = [r for r in subset if r["gold_visible"] is not None]
        hits = [r for r in comparable if r["gold_visible"] == r["gold"]]
        summary[run] = {
            "total": len(subset), "status": Counter(r["status"] for r in subset),
            "exact": sum(r["exact"] for r in subset), "score_disagreement": sum(r["exact"] != r["official_pass"] for r in subset),
            "label_disagreement": sum(not r["official_gold_matches"] for r in subset),
            "wording_disagreement": sum(not r["same_wording"] for r in subset),
            "with_receipts": len(comparable), "visible_all": len(hits),
            "visible_all_missed": sum(not r["exact"] for r in hits),
            "upstream_mismatch": sum(r["gold_visible"] != r["gold_retrieved_upstream"] for r in comparable),
            "unseen_submission": sum(bool(r["final_not_in_receipts"]) for r in comparable),
            "variants": sum(bool(r["variants"]) for r in comparable),
            "zero_any": sum(bool(r["zero_prices"]) for r in comparable),
            "rules": {k:sum(r["rule_pass"][k] for r in comparable) for k in ("raw_min", "positive_min", "overlap_min")},
            "catalog": sum((Counter(r["catalog_crosscheck"]) for r in comparable), Counter())}
    return summary


def write(name,data):
    (ROOT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", "utf8")


if __name__ == "__main__":
    ref = reference()
    catalog = export()
    rows = []
    excluded = {}
    for run in RUNS + ADDITIONAL:
        if not file(run).exists():
            excluded[run] = "not_cached"
            continue
        data = file(run).read_bytes()
        check(run, data)
        records = json.loads(data)["results"]
        selected = [r for r in records if r["task_id"] in ref]
        if len(records) != 91 or len(selected) != 26 or len(set(r["task_id"] for r in selected)) != 26:
            excluded[run] = {"archive_tasks":len(records), "cheapest": len(selected)}
            continue
        rows.extend(task_results(r, ref, run, catalog) for r in selected)
    write("tasks.json",rows)
    write("matches.json",controls(rows))
    write("summary.json",{"runs":summarize(rows),"excluded":excluded,"catalog_items":len(catalog),
                          "rules_sha256":hashlib.sha256((ROOT / "rules.py").read_bytes()).hexdigest()})
    print(len(rows), "rows", len(rows) // 26, "complete archives", len(catalog), "catalog rows")
