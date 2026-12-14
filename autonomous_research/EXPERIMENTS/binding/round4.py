"""Permute independent producers before a noncommutative final binding task."""
import argparse
import hashlib
import json
import math
from collections import Counter
from fractions import Fraction
from round1 import ROOT, parse_ref, records, save
from round2 import OPS, run_math


def build():
    results = []
    for row, calls, _ in records():
        if len(calls)<3 or not all(c["name"] in OPS and set(c["arguments"])=={"arg_0","arg_1"} for c in calls):
            continue
        if calls[-1]["name"] not in {"divide","subtract"}:
            continue
        a,b = [parse_ref(calls[-1]["arguments"][s]) for s in ("arg_0","arg_1")]
        if not a or not b or set([a[0],b[0]]) != {calls[-2]["label"],calls[-3]["label"]}:
            continue
        if any(parse_ref(v)==(calls[-3]["label"],"result") for v in calls[-2]["arguments"].values()):
            continue
        carry = {s:parse_ref(calls[-1]["arguments"][s])[0] for s in ("arg_0","arg_1")}
        swapped = {"arg_0":carry["arg_1"],"arg_1":carry["arg_0"]}
        try:
            original = run_math(calls)
            if not math.isclose(float(original),float(row["gold_answer"]),rel_tol=1e-6,abs_tol=1e-8):
                continue
            alternative = run_math(calls,len(calls)-1,swapped)
        except (TypeError, ValueError, ZeroDivisionError, KeyError, OverflowError):
            continue
        if alternative == original:
            continue
        pair = {"task":row["sample_id"],"question":row["input"],"operator":calls[-1]["name"],
                "original_result":str(original),"reverse_operand_result":str(alternative),"conditions":{}}
        for condition, ordered in [("released",calls[:-1]),("legal_swap",calls[:-3]+[calls[-2],calls[-3]])]:
            history = []
            names = {}
            values = {}
            for i,c in enumerate(ordered):
                names[c["label"]] = f"R{i+1}"
                shown, numbers = [], []
                for s in ("arg_0","arg_1"):
                    v = c["arguments"][s]
                    ref = parse_ref(v)
                    numbers.append(values[ref[0]] if ref else Fraction(str(v)))
                    shown.append(names[ref[0]] if ref else v)
                x = OPS[c["name"]](*numbers)
                values[c["label"]] = x
                history.append({"handle":names[c["label"]],"operation":c["name"],"arguments":shown,"result":str(x)})
            target = [names[a[0]],names[b[0]]]
            pair["conditions"][condition]={"history":history,"answer":target,
                                           "positional":[history[-2]["handle"],history[-1]["handle"]]}
        results.append(pair)
    return sorted(results,key=lambda r:hashlib.sha256(("20261210|"+r["task"]).encode()).hexdigest())


if __name__=="__main__":
    pairs = build()
    save("round4_pairs.json",pairs)
    stats={"eligible":len(pairs),"operators":Counter(r["operator"] for r in pairs)}
    for cond in ("released","legal_swap"):
        stats[cond] = sum(r["conditions"][cond]["answer"]==r["conditions"][cond]["positional"] for r in pairs)
    save("round4.json",stats)
    print(json.dumps(stats))
    for r in pairs[:12]:
        print(r["task"],r["question"][:170])
