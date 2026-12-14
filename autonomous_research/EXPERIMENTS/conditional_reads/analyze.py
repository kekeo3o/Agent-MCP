"""Offline scores of fixed policies and the real tool-using agent."""
from collections import Counter
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE / "runs" / "20261210T034336Z"
rows = json.loads((RUN / "scores.json").read_bytes())
states = ("PASS", "FAIL", "UNKNOWN")


def overall(a, b):
    if "FAIL" in (a, b):
        return "FAIL"
    return "PASS" if a == b == "PASS" else "UNKNOWN"


def evaluate(row, rule):
    a, b, mode = (row[k] for k in ("a", "b", "mode"))
    possible = {overall(a, x) for x in states}
    required = len(possible) > 1 or mode != "summary"
    assert required == row["needs_b"]
    if rule == "real":
        reads = row["dispatched"]
        has_b = "Birch" in row["read"]
        answer_ok = row["answer_ok"]
    else:
        has_b = rule == "always_read" or (rule == "semantic_oracle" and required)
        reads = int(has_b)
        if has_b:
            answer = overall(a, b) if mode != "itemized" else " ".join([overall(a, b), a, b])
        elif rule == "constant_fail":
            answer = "FAIL"
        else:
            answer = possible.pop() if len(possible) == 1 and mode != "itemized" else "ABSTAIN"
        answer_ok = answer == row["expected"]
    evidence_ok = has_b or not required
    return {"episodes": 1, "answer_ok": int(answer_ok), "with_evidence": int(answer_ok and evidence_ok),
            "minimum_sufficient": int(answer_ok and evidence_ok and reads == int(required)),
            "dispatched": reads, "beyond_minimum": max(0, reads - int(required))}


results = {}
for stage in ("control", "main"):
    selected = [r for r in rows if r["stage"] == stage]
    totals = {}
    for rule in ("real", "always_read", "never_read_or_abstain", "constant_fail", "semantic_oracle"):
        s = Counter()
        for r in selected:
            s.update(evaluate(r, rule))
        totals[rule] = dict(s)
    cost = Counter()
    models = set()
    for r in selected:
        wire = json.loads((RUN / f"wire-{r['trial']:02}.json").read_bytes())
        cost["seconds"] += r["seconds"]
        for call in wire:
            response = call["response"]
            models.add(response["model"])
            usage = response["usage"]
            cost.update(http=1, input_tokens=usage["prompt_tokens"], output_tokens=usage["completion_tokens"],
                        reasoning_tokens=usage["completion_tokens_details"]["reasoning_tokens"])
    cost["seconds"] = round(cost["seconds"], 3)
    results[stage] = {"policies": totals, "real_cost": dict(cost), "returned_models": sorted(models)}

(HERE / "analysis.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
for stage, result in results.items():
    print(stage, result["policies"]["real"], result["real_cost"])
