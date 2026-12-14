"""Teacher-forced binding selection and closed-form numeric replay with one call changed."""
from collections import Counter
from fractions import Fraction
import json
import math
import operator
from round1 import records, ROOT, parse_ref, save

OPS = {"add":operator.add, "subtract":operator.sub, "multiply":operator.mul, "divide":operator.truediv}


def run_math(calls, changed=-1, choices=None):
    outputs = {}
    for i, call in enumerate(calls):
        vals = []
        for slot in ("arg_0", "arg_1"):
            raw = call["arguments"][slot]
            ref = parse_ref(raw)
            if ref:
                label = choices[slot] if i == changed else ref[0]
                vals.append(outputs[label])
            else:
                vals.append(Fraction(str(raw)))
        val = OPS[call["name"]](*vals)
        outputs[call["label"]] = val
    return val


def select(candidates, seen_sources, reverse):
    """Use recent unused producers, assign older first unless reverse is requested."""
    assigned = {}
    used = set()
    for slot in reversed(list(candidates)) if not reverse else candidates:
        choices = candidates[slot]
        eligible = [p for p in choices if p not in used]
        fresh = [p for p in eligible if p not in seen_sources]
        assigned[slot] = (fresh or eligible or choices)[-1]
        used.add(assigned[slot])
    return assigned


def main():
    counts = Counter()
    by_rule = {n:Counter() for n in ["latest","unused_lifo","unused_fifo_slots"]}
    raw = []
    for r, calls, docs in records():
        if not all(c["name"] in OPS and set(c["arguments"]) == {"arg_0","arg_1"} for c in calls):
            counts["outside_four_ops"] += 1
            continue
        try:
            original = run_math(calls)
            matches = math.isclose(float(original),float(r["gold_answer"]),rel_tol=1e-6,abs_tol=1e-8)
        except (ValueError, TypeError, OverflowError, KeyError, ZeroDivisionError):
            counts["reference_not_numeric_or_undefined"] += 1
            continue
        if not matches:
            counts["reference_disagrees_final"] += 1
            continue
        counts["eligible_tasks"] += 1
        history = []
        used_sources = set()
        for i,c in enumerate(calls):
            slots = {slot:parse_ref(v)[0] for slot,v in c["arguments"].items() if parse_ref(v)}
            ref_types = {past["label"]:docs[past["name"]]["output_parameters"]["result"]["type"] for past in history}
            candidates = {s:[p for p in ref_types if ref_types[p] == ref_types[g]] for s,g in slots.items()}
            if any(len(l)>1 for l in candidates.values()):
                counts["ambiguous_calls"] += 1
                rules = {"latest":{s:l[-1] for s,l in candidates.items()},
                         "unused_lifo":select(candidates, used_sources, True),
                         "unused_fifo_slots":select(candidates, used_sources, False)}
                for method, choices in rules.items():
                    m = by_rule[method]
                    exact = choices == slots
                    try:
                        final = run_math(calls, i, choices)
                        same_value = final == original
                        error = None
                    except ZeroDivisionError:
                        same_value, error = False, "division_by_zero"
                    m["calls"] += 1
                    m["exact_source_assignment"] += int(exact)
                    m["same_final_value"] += int(same_value)
                    m["wrong_source_same_final"] += int(not exact and same_value)
                    m["arithmetic_error"] += int(bool(error))
                    swapped = (not exact and len(slots)==2 and c["name"] in {"add","multiply"}
                               and sorted(choices.values()) == sorted(slots.values()))
                    m["commutative_swaps"] += int(swapped)
                    raw.append({"task":r["sample_id"],"i":i,"callee":c["name"],"rule":method,
                                "gold":slots,"choice":choices,"source_exact":exact,"final_equal":same_value,
                                "error":error,"commutative_swap":swapped})
            used_sources.update(slots.values())
            history.append(c)
    save("round2.json", {"counts":counts,"rules":by_rule})
    (ROOT/"round2_calls.jsonl").write_text("".join(json.dumps(x)+"\n" for x in raw),encoding="utf-8")
    print(json.dumps({"counts":counts,"rules":by_rule},indent=2))


if __name__ == "__main__":
    main()
