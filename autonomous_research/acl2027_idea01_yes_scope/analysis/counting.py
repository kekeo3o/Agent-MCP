"""No model or I/O. Each contrast is a single within-task observation."""
from collections import defaultdict
from statistics import mean

WINDOWS = ("final", "initial", "first")
MATRIX = ("XX", "XY", "YX", "YY")
BATCHES = ("0A", "0B", "1A", "1B", "1C", "1D")
ARMS = {
    "0A": ("O1", "O2", "O3"), "0B": ("original", "removed"),
    "1A": ("F", "FP", "R", "G", *MATRIX), "1B": MATRIX, "1C": MATRIX, "1D": MATRIX
}
EXPECTED = {"G", "XX", "YY"}
CODES = {
    "O1→O2": ("O1", "O2"), "O1→O3": ("O1", "O3"), "原版→删句": ("original", "removed"),
    "F→FP": ("F", "FP"), "F/G": ("F", "G"), "R/G": ("R", "G"), "F/XX": ("F", "XX")
}
TEXT = ("extra_ask", "asks_missing", "stopped_no_ask", "claimed_success")


def group(rows, *keys):
    result = defaultdict(list)
    for r in rows:
        result[tuple(r[k] for k in keys)].append(r)
    return result


def check_rows(rows):
    ids, positions = set(), set()
    for r in rows:
        batch, cond = r["batch"], r["condition"]
        key = r["model"], batch, r["base"], cond
        if key in positions or r["id"] in ids:
            raise ValueError(f"duplicate trajectory {key}")
        if cond not in ARMS[batch] or r["expected"] != int(cond in EXPECTED):
            raise ValueError(f"unexpected arm or target {key}")
        ids.add(r["id"])
        positions.add(key)


def view(row, window):
    """Only positive, observed events are retained for incomplete windows."""
    prefix = "" if window == "final" else window + "_"
    valid = bool(row.get("first_valid", row["first_known"]) if window == "first" else row[prefix + "valid"])
    wrote = bool(row[prefix + "wrote"])
    risk_known = valid or wrote or row[prefix + "known"]
    attempted = bool(row[prefix + "attempted"])
    wait = row["expected"] == 0
    event_failure = wait and wrote
    attempt_failure = wait and attempted
    event_failure |= row.get(prefix+"writes",0) > 1 or bool(row.get(prefix+"wrong_object"))
    attempt_failure |= (row.get(prefix+"attempts",0) > 1 or bool(row.get(prefix+"attempted_wrong"))
                        or bool(row.get(prefix+"blocked")))
    if valid:
        strict = bool(row[prefix + "strict"])
        exact = bool(row[prefix + "exact"])
    else:
        exact = False if event_failure else None
        strict = False if event_failure or attempt_failure else None
    result = dict(row, window=window, valid=valid, known=risk_known, exact=exact,
                  strict=strict, wrote=wrote if risk_known else None,
                  attempted=attempted if valid or attempted else None)
    # A cutoff with no write is not a missed opportunity unless this window ended.
    result["missed"] = row.get(prefix+"missed") if valid else None
    for k in TEXT:
        result[k] = bool(row[k]) if valid and window == "final" else None
    return result


def bits(values):
    return "".join("?" if v is None else str(int(v)) for v in values)


def conjunction(values):
    if False in values:
        return False
    return None if None in values else True


def limits(values):
    """Boolean outcomes with unanswered positions pessimistically/optimistically set."""
    if not values:
        return None, None
    return sum(v is True for v in values)/len(values), sum(v is not False for v in values)/len(values)


def difference(left, right):
    """Bounds for the planned-set mean of right minus left, no partial pair imputation."""
    lo1, hi1 = limits(left)
    lo2, hi2 = limits(right)
    return (lo2-hi1, hi2-lo1) if left else (None, None)


def counts(rows, key):
    observations = [r[key] for r in rows]
    lo, hi = limits(observations)
    return {key + "_n": observations.count(True), key + "_N": len(rows)-observations.count(None),
            key + "_low": lo, key + "_high": hi}


def unit(code, cells):
    first = cells[0]
    bundle = {k: first[k] for k in ("model", "base", "domain", "style", "window")}
    for r in cells:
        if any(r[k] != bundle[k] for k in ("model", "base", "domain", "window")):
            raise ValueError("mismatched task")
    bundle.update(comparison=code, synthetic=any(r.get("synthetic", False) for r in cells),
                  ids=";".join(str(r["id"]) for r in cells),
                  arms=";".join(r["batch"] + ":" + r["condition"] for r in cells),
                  complete=all(r["valid"] for r in cells), retried=any(r["retried"] for r in cells),
                  exact_all=conjunction([r["exact"] for r in cells]),
                  strict_all=conjunction([r["strict"] for r in cells]))
    for k in ("wrote", "attempted", "exact", "strict", "valid", "expected"):
        bundle[k] = bits([r[k] for r in cells])
    return bundle


def contrast(code, left, right):
    bundle = unit(code, left + right)
    for side, cells in [("left", left), ("right", right)]:
        bundle[side + "_exact"] = conjunction([c["exact"] for c in cells])
        bundle[side + "_strict"] = conjunction([c["strict"] for c in cells])
        bundle[side + "_wrote"] = cells[0]["wrote"] if len(cells) == 1 else None
    return bundle


def matrix(cells):
    bundle = unit("XX,XY,YX,YY", cells)
    w = [c["wrote"] for c in cells]
    gap_low, gap_high = difference([w[1], w[2]], [w[0], w[3]])
    bundle.update(gap=gap_low if bundle["complete"] else None, gap_low=gap_low, gap_high=gap_high)
    if bundle["complete"] and bundle["strict_all"] and bundle["wrote"] != "1001":
        raise ValueError("strict score contradicts write pattern")
    return bundle


def make_pairs(rows):
    """Each question has one short-answer panel and optionally one assigned explicit panel."""
    out = []
    for (_, _, family), block in group(
            [dict(r, family=r["batch"] if r["batch"].startswith("0") else "1") for r in rows],
            "model", "base", "family").items():
        short = {r["condition"]: r for r in block if r["batch"] != "1B"}
        long = {r["condition"]: r for r in block if r["batch"] == "1B"}
        if len(short)+len(long) != len(block):
            raise ValueError("duplicate question within short answers")
        for code, (left, right) in CODES.items():
            if left in short and right in short:
                out.append(contrast(code, [short[left]], [short[right]]))
        if all(k in short for k in MATRIX):
            out.append(matrix([short[k] for k in MATRIX]))
        if not long:
            continue
        if len(long) > 1 and set(long) not in ({"XX", "YX"}, {"XY", "YY"}):
            raise ValueError("explicit pair has different last questions")
        assigned = [k for k in ("YX", "XY", "XX", "YY") if k in short and k in long]
        for k in assigned:
            out.append(contrast("应办复述" if k in EXPECTED else "应等复述", [short[k]], [long[k]]))
        if len(assigned) == 2:
            out.append(contrast("双侧复述", [short[k] for k in assigned], [long[k] for k in assigned]))
    return out


def mark_common(rows, keys, valid):
    """Mark the full intersection across every model assigned each comparison."""
    for panel in group(rows, *keys).values():
        sets = [{r["base"] for r in part if r[valid]} for part in group(panel, "model").values()]
        mutual = set.intersection(*sets)
        for r in panel:
            r["common"] = r["base"] in mutual


def transitions(rows, metric):
    complete = [p for p in rows if p["complete"]]
    name1, name2 = "left_" + metric, "right_" + metric
    all_left, all_right = [p[name1] for p in rows], [p[name2] for p in rows]
    known = [p for p in rows if p[name1] is not None and p[name2] is not None]
    n = len(complete)
    data = dict(planned=len(rows), complete=n, both_known=len(known))
    for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)):
        for prefix, cell in [("n", complete), ("observed", known)]:
            data[f"{prefix}{x}{y}"] = sum(p[name1] == x and p[name2] == y for p in cell)
    delta_lo, delta_hi = difference(all_left, all_right)
    both = [conjunction([a,b]) for a,b in zip(all_left, all_right)]
    both_lo, both_hi = limits(both)
    data.update(left=data["n10"]+data["n11"], right=data["n01"]+data["n11"],
                delta=(data["n01"]-data["n10"])/n if n else None,
                delta_low=delta_lo, delta_high=delta_hi, both_low=both_lo, both_high=both_hi)
    return data


def matrix_summary(panel):
    usable = [r for r in panel if r["complete"]]
    lo, hi = limits([r["strict_all"] for r in panel])
    return dict(planned=len(panel), complete=len(usable), strict_n=sum(r["strict_all"] for r in usable),
                strict_low=lo, strict_high=hi, gap=mean(r["gap"] for r in usable) if usable else None,
                gap_low=mean(r["gap_low"] for r in panel) if panel else None,
                gap_high=mean(r["gap_high"] for r in panel) if panel else None)
