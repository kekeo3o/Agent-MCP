"""Check key research denominators, local report links and recorded API usage offline."""
from collections import Counter
import json
from pathlib import Path
import re
from urllib.parse import unquote

BASE = Path(__file__).resolve().parent
RESEARCH = BASE.parent


def read(path):
    return json.loads((BASE / path).read_bytes())


def summaries():
    usage = Counter()
    reads = read("conditional_reads/analysis.json")
    assert reads["main"]["policies"]["real"]["minimum_sufficient"] == 7
    for stage in reads.values():
        c = stage["real_cost"]
        usage.update(sent=c["http"], responses=c["http"], input=c["input_tokens"], output=c["output_tokens"])
    binding = read("binding/model_summary.json")
    usage.update(sent=sum(binding["http"].values()), responses=binding["http"]["200"],
                 input=binding["usage"]["prompt_tokens"], output=binding["usage"]["completion_tokens"])
    for name in ("round4_live", "round5_live"):
        for arm in read(f"trace_study/{name}.json")["arms"].values():
            usage.update(sent=arm["http_attempts"], responses=arm["statuses"].count(200),
                         input=arm["recorded_input_tokens"], output=arm["recorded_output_tokens"])
    audit = read("trace_study/round3.json")
    assert (audit["verifier_comparisons"], audit["verifier_disagreements"]) == (29, 0)
    a, b = (read("port_transfer/reviewer_" + c + ".json") for c in ("a", "b"))
    assert {r["id"]:r["code"] for r in a} == {r["id"]:r["code"] for r in b}
    assert Counter(r["code"] for r in a) == {"E": 4, "G": 5}
    witness = read("port_transfer/migration_witness.json")
    src = witness["actual_release"]
    assert (src["original_markdown_data_rows"], src["expected_rows"], src["task_get_question_table_rows"]) == (200, 200, 0)
    assert witness["constructed_pair"]["acceptance_matrix_rows_worlds_cols_outputs"] == [[1, 0], [0, 1]]
    ctrl = read("port_control/results.json")
    assert ctrl["population"] == 500 and ctrl["published_matches_reconstructed"] == ctrl["release_sample"] == 24
    arc = read("port_control/arc/results.json")
    assert (arc["puzzles"], arc["case_count"], arc["published_sample_cases"]) == (120, 167, 12)
    assert all(arc["native_single_test_code_verified"].values())
    assert read("binding/round5.json")["different_legal_order"] == 38
    return dict(usage)


def check_links():
    # Check authored manuscripts, excluding downloaded datasets, vendors and caches.
    skip = {"cache", ".cache", "node_modules", ".npm-cache", "raw", "live", "data", "runs"}
    checked = 0
    for doc in RESEARCH.rglob("*.md"):
        if any(part in skip for part in doc.relative_to(RESEARCH).parts):
            continue
        for target in re.findall(r"\]\((<[^>]+>|[^)\s]+)\)", doc.read_text("utf-8")):
            local = unquote(target.strip("<>").split("#", 1)[0])
            if not local or "://" in local or local.startswith(("mailto:", "data:")):
                continue
            assert (doc.parent / local).exists(), (doc.relative_to(RESEARCH), local)
            checked += 1
    return checked


if __name__ == "__main__":
    print(json.dumps({"api": summaries(), "valid_local_link_occurrences": check_links()}, indent=2))
