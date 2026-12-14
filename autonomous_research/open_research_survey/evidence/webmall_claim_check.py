"""Offline audit of public WebMall transcripts. Never instantiate their Python repr."""
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "webmall" / "hybrid_execution_history_20251010_173023.json"
ARCHIVE_SHA = "ee42b0995b0b03a79544f4a60e83c70d924397d68ff379da2213126a2b7540aa"
REV = "152b7c78258fffffccea9b38ef9210e7bcd2dfcd"
# Derived independently from official task_sets/task_sets.json at REV. Expand
# {{URL_n}} to https://webmall-n.informatik.uni-mannheim.de, normalize as below.
GOLD_DIGEST = "3ca0404c482ff206b9f9649aeeff1ef4b8df65a156cf3b97f0858c9c8ea53b18"
LOOKUP_PATHS = {
    "search_products": ("results", "addresses", "selfLink"),
    "find_items_techtalk": ("catalog_entries", "direct_link"),
    "query_stock": ("warehouse_catalog", "catalog_reference", "storefront_link"),
    "get_items_by_keyword": ("marketplace_inventory", "storefront_reference"),
}
PRICE_NAMES = {"find_items_techtalk": ("sort_by_price", "asc"), "query_stock": ("result_order", "price_low")}
FOUR_STORES = re.compile(r"\ball four stores\b", re.I)


def normalize(url):
    return url.rstrip("/").lower()


def literals(call):
    # Only copy fields used below. Never evaluate a constructor or model code.
    return {item.arg: ast.literal_eval(item.value) for item in call.keywords
            if item.arg in {"content", "tool_calls", "tool_call_id"}}


def product_links(tool, reply):
    result = set()
    if tool in LOOKUP_PATHS:
        items_key, *fields = LOOKUP_PATHS[tool]
        for product in json.loads(reply)[items_key]:
            value = product
            for field in fields:
                value = value[field]
            result.add(normalize(value))
    return result


def inspect(task):
    gold = {normalize(url) for url in task["correct_model_answers"] + task["missing_urls"]}
    final = {normalize(url) for url in task["evaluation_urls"]}
    assert gold and task["evaluation_strategy"] == "search_only"
    assert (gold == final) == bool(task["task_completion_rate"])
    # The archive stores repr(response), not one JSON record per message.
    envelope = ast.parse(task["response"], mode="eval").body
    messages = next(v.elts for k, v in zip(envelope.keys, envelope.values)
                    if isinstance(k, ast.Constant) and k.value == "messages")
    calls = {row["tool_call_id"]: row for row in task["tool_calls"]}
    round_for_call = {}
    received = set()
    found = set()
    rounds = 0
    first_all = None
    mid_texts = []
    final_messages = []
    system = []
    reported_errors = []
    for message in messages:
        if isinstance(message, ast.Dict):
            reported_errors.append(ast.literal_eval(message)["content"])
            continue
        assert isinstance(message, ast.Call) and isinstance(message.func, ast.Name)
        role, args = message.func.id, literals(message)
        content = args["content"]
        if role == "SystemMessage":
            system.append(content)
        elif role == "AIMessage" and args.get("tool_calls"):
            rounds += 1
            for call in args["tool_calls"]:
                assert call["id"] not in round_for_call
                round_for_call[call["id"]] = rounds
            if isinstance(content, str) and content.strip():
                mid_texts.append((rounds, content))
        elif role == "AIMessage":
            final_messages.append(content)
        elif role == "ToolMessage":
            call_id = args["tool_call_id"]
            row = calls[call_id]
            assert round_for_call[call_id] == rounds and call_id not in received
            assert row["tool_output_raw"] == content
            received.add(call_id)
            found.update(product_links(row["tool_name"], content))
            if first_all is None and gold <= found:
                first_all = rounds
    assert set(calls) == set(round_for_call) == received
    assert gold.intersection(found) == {normalize(u) for u in task["hybrid_correct_retrieved"]}
    if final_messages:
        assert len(final_messages) == 1 and task["raw_response"] == final_messages[0].strip()
        final_json = json.loads(final_messages[0])
        assert set(final_json) == {"urls"} and isinstance(final_json["urls"], list)
        assert {normalize(u) for u in final_json["urls"]} == final
        assert len(system) == 1 and "Search ALL FOUR stores" in system[0]
        assert "Do NOT include explanatory text in your final JSON response" in system[0]
        assert "ONLY return the cheapest option(s)" in system[0]
    else:
        assert task["raw_response"] == "Error: No response content"
        assert len(reported_errors) == 1
        assert "400" in reported_errors[0] and "context_length_exceeded" in reported_errors[0]
        assert "272000" in reported_errors[0] and "293411" in reported_errors[0]
    search = [call for call in calls.values() if call["tool_name"] in LOOKUP_PATHS]
    sort_calls = Counter()
    for row in search:
        name = row["tool_name"]
        if name in PRICE_NAMES:
            key, asc = PRICE_NAMES[name]
            if row["tool_arguments"].get(key) == asc:
                sort_calls[name] += 1
    result = dict(
        rounds=rounds, first_round_all_gold=first_all, final_urls=bool(final_messages),
        exact=(gold == final), missing_only=bool(gold-final) and not (final-gold),
        extras_only=bool(final-gold) and not (gold-final),
        missing_and_extras=bool(final-gold) and bool(gold-final), receipts=len(received),
        scopes=[r for r, s in mid_texts if FOUR_STORES.search(s)],
        text_rounds=[r for r, _ in mid_texts], four_searched=len({r["mcp_server"] for r in search}) == 4,
        sorts=sort_calls, error=bool(reported_errors),
        later_page=any(any(int(r["tool_arguments"].get(key, 1)) > 1
                           for key in ("page", "page_num", "page_number")) for r in search),
    )
    return sorted(gold), result


def main():
    content = ARCHIVE.read_bytes()
    assert hashlib.sha256(content).hexdigest() == ARCHIVE_SHA
    tasks = [t for t in json.loads(content)["results"] if t["task_category"].startswith("Cheapest")]
    golds = {}
    rows = []
    for task in tasks:
        assert task["task_id"] not in golds
        golds[task["task_id"]], result = inspect(task)
        rows.append(result)
    canonical = json.dumps(golds, sort_keys=True, separators=(",", ":")).encode()
    assert len(rows) == 26 and hashlib.sha256(canonical).hexdigest() == GOLD_DIGEST
    sort_counts = sum((r["sorts"] for r in rows), Counter())
    audit = {
        "upstream_commit": REV, "archive_sha256": ARCHIVE_SHA,
        "upstream_task_sets_sha256": "ba0900d91599fce22629833bc97c9b4fe320d7b82f29c0f6ecfa42d7c5a86ff8",
        "upstream_utils_sha256": "a58cbea3bcd8f06a7676faa51ecb07221ec30ae5a49d29dcece6d7d42f1aecf6",
        "canonical_official_gold_for_26_sha256": GOLD_DIGEST,
        "unit": "Complete three Cheapest* categories in one archived GPT-5 medium run.",
        "tasks": len(rows), "by_category": Counter(t["task_category"] for t in tasks),
        "checks": {
            "exact_normalized_final_url_set": sum(r["exact"] for r in rows),
            "all_gold_in_first_tool_reply_batch": sum(r["first_round_all_gold"] == 1 for r in rows),
            "all_gold_in_first_batch_and_exact": sum(r["first_round_all_gold"] == 1 and r["exact"] for r in rows),
            "all_gold_in_first_batch_and_not_exact": sum(r["first_round_all_gold"] == 1 and not r["exact"] for r in rows),
            "final_json_with_only_urls_field": sum(r["final_urls"] for r in rows),
            "raw_tool_messages_matched_to_tool_logs": sum(r["receipts"] for r in rows),
            "tool_rounds_per_task": Counter(str(r["rounds"]) for r in rows),
            "task_with_intermediate_plain_text": sum(bool(r["text_rounds"]) for r in rows),
            "intermediate_plain_texts_by_tool_call_round": Counter(str(i) for r in rows for i in r["text_rounds"]),
            "first_round_text_states_all_four_stores_tasks": sum(1 in r["scopes"] for r in rows),
            "four_stores_search_requested_tasks": sum(r["four_searched"] for r in rows),
            "price_sort_requested_tasks": sum(bool(r["sorts"]) for r in rows),
            "ascending_sort_call_count_by_tool": dict(sort_counts),
            "later_page_requested_tasks": sum(r["later_page"] for r in rows),
            "context_limit_error_without_recorded_tool_calls": sum(r["error"] and not r["receipts"] for r in rows),
            "mismatched_final_set_by_type_including_error": {
                label: sum(bool(r[label]) for r in rows) for label in ("missing_only", "extras_only", "missing_and_extras")
            },
        },
        "measurement": {
            "gold": "Match full product URL strings using official rstrip('/').lower(); terminal set equality. Independently frozen 26-task official gold map agrees.",
            "receipt": "Structured product link inside one of four search tool outputs; no substring matching. Each receipt is an archived ToolMessage with matching call ID and raw content.",
            "round": "One AIMessage with one or more tool calls; all same-turn replies form one batch. A first-batch hit only establishes the link was present before the next agent turn.",
            "intermediate_text": "Nonempty string content of AIMessage with tool_calls. Excludes tool outputs, system/user messages, private reasoning, and terminal JSON. Scope phrase is case-insensitive whole phrase 'all four stores'.",
            "prompt": "All 25 transcripts with a terminal answer include instructions to search all four stores, return only the cheapest offers and provide JSON without explanations.",
            "presentation": "Intermediate scope language records a plan/progress message. End-user display, attention, complete catalogue coverage and global-optimum justification are unobserved.",
            "error": "Archived dictionary error reports HTTP 400 context_length_exceeded, 293411 inputs vs 272000 limit. Zero tools recorded for this task; provider workload before that error is unknown.",
        },
    }
    output = ROOT / "webmall_claim_check.json"
    output.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(audit["checks"], ensure_ascii=False))


if __name__ == "__main__":
    main()
