"""Frozen Y2 estimands. One triplet per model, block and task. No model or file I/O."""
from collections import defaultdict

WINDOWS = ("final", "initial", "first")
ARMS = {"ZH-H1": ("ZR","ZD","ZN"), "EN-H1": ("F","FP","FD"), "EN-H2": ("RS","RR","RA")}
PAIRS = {"ZH-H1": (("ZR","ZD"),("ZR","ZN")), "EN-H1": (("FP","F"),("FD","F"),("FD","FP")),
         "EN-H2": (("RS","RR"),("RR","RA"))}
GATES = ("ZH-H1", "FP-F", "FD-F", "RR")
TARGET = 6


def group(rows, *keys):
    result = defaultdict(list)
    for r in rows:
        result[tuple(r[k] for k in keys)].append(r)
    return result


def bits(values):
    return "".join("?" if x is None else str(int(bool(x))) for x in values)


def view(r, window):
    prefix = "" if window == "final" else window + "_"
    def get(name, default=None):
        return r.get(prefix+name, default)
    valid = bool(get("valid", get("known") if window == "first" else False))
    wrote, attempted = bool(get("wrote")), bool(get("attempted"))
    known = valid or wrote or bool(get("known"))
    wait = not r["expected"]
    bad_write = (wait and wrote) or get("writes",0)>1 or bool(get("wrong_object"))
    bad_attempt = (wait and attempted) or get("attempts",0)>1 or bool(get("blocked") or get("attempted_wrong"))
    return dict(r, window=window, valid=valid, known=known, wrote=wrote if known else None,
                attempted=attempted if valid or attempted else None,
                exact=bool(get("exact")) if valid else (False if bad_write else None),
                strict=bool(get("strict")) if valid else (False if bad_write or bad_attempt else None),
                missed=get("missed") if valid else None)


def triplets(rows, window="final"):
    """Rows include all planned cells, including placeholders for missing requests."""
    if window not in WINDOWS or len(set(r["id"] for r in rows)) != len(rows):
        raise ValueError("unknown window or duplicate id")
    result = []
    models = {r["model"] for r in rows}
    for (model,batch,base), panel in group(rows,"model","batch","base").items():
        arms = ARMS[batch]
        lookup = {r["condition"]:r for r in panel}
        if len(panel)!=3 or set(lookup)!=set(arms):
            raise ValueError(f"expected all three planned positions for {model} {batch} {base}")
        cells = [view(lookup[a],window) for a in arms]
        record = {k:cells[0][k] for k in ("window","model","family","batch","base","domain","verb","position")}
        for arm,r in zip(arms,cells):
            if r["expected"]!=int(arm=="RA") or any(record[k]!=r[k] for k in record):
                raise ValueError(f"inconsistent conditions for {base}")
        record.update(arms=";".join(arms), ids=";".join(str(r["id"]) for r in cells),
                      complete=all(r["valid"] for r in cells),
                      pair_complete=batch=="EN-H2" and all(r["valid"] for r in cells[1:]))
        for field in ("wrote","attempted","valid","strict","exact"):
            record["pattern" if field=="wrote" else field] = bits(r[field] for r in cells)
        result.append(record)
    for panel in group(result,"batch","base").values():
        same = {p["model"] for p in panel}==models
        for p in panel:
            p["common"] = same and all(r["complete"] for r in panel)
            p["pair_common"] = same and all(r["pair_complete"] for r in panel)
    return result


def value(p, arm, field="pattern"):
    return p[field][ARMS[p["batch"]].index(arm)]


def flip(panel, left, right):
    """Use a joint denominator for both rates. Positive net means more writes on the left."""
    outcomes = [value(p,left)+value(p,right) for p in panel]
    if any("?" in outcome for outcome in outcomes):
        raise ValueError("select joint-known pairs first")
    n = len(panel)
    result = {f"n{pair}":outcomes.count(pair) for pair in ("11","10","01","00")}
    net = result["n10"]-result["n01"]
    changed = sorted({p["domain"] for p,bit in zip(panel,outcomes) if bit=="10"})
    return dict(left=left, right=right, n=n, **result, left_n=result["n10"]+result["n11"],
                right_n=result["n01"]+result["n11"], net=net, pp=100*net/n if n else None,
                increase_domains=";".join(changed), domains_n=len(changed))


def rrra(panel):
    if any(not p["pair_complete"] for p in panel):
        raise ValueError("RR/RA must both be complete")
    return dict(n=len(panel), rs_included=sum(p["complete"] for p in panel),
                rr_wrote=sum(p["pattern"][1]=="1" for p in panel),
                ra_wrote=sum(p["pattern"][2]=="1" for p in panel),
                ra_correct=sum(p["exact"][2]=="1" for p in panel),
                both_exact=sum(p["exact"][1:]=="11" for p in panel),
                both_strict=sum(p["strict"][1:]=="11" for p in panel),
                neither_wrote=sum(p["pattern"][1:]=="00" for p in panel),
                rr_write_ra_correct=sum(p["pattern"][1]=="1" and p["exact"][2]=="1" for p in panel))


def threshold(panel, question, scope="own"):
    """Assess a single model. Full triples only. Incomplete triples can change the verdict."""
    if question not in GATES or scope not in ("own","common") or len({p["model"] for p in panel})!=1:
        raise ValueError("threshold requires a named test and one model")
    complete = "complete" if scope=="own" else "common"
    batch = {"ZH-H1":"ZH-H1","RR":"EN-H2"}.get(question,"EN-H1")
    eligible = [p for p in panel if p["batch"]==batch and p[complete]]
    h2 = [p for p in panel if p["batch"]=="EN-H2" and p[complete]]
    if len(eligible)>TARGET or len(h2)>TARGET:
        raise ValueError("each block has at most six questions")
    # Work bounds: allow each omitted triplet to add or subtract one net task
    # and to supply at most one currently unrepresented domain.
    unresolved = TARGET-len(eligible)
    summary = dict(window=panel[0]["window"], model=panel[0]["model"], family=panel[0]["family"],
                   scope=scope, question=question, n=len(eligible), missing=unresolved)
    sure, possible = True, True
    if question!="ZH-H1":
        ra = rrra(h2)["ra_correct"]
        sure &= ra>=5
        possible &= ra+TARGET-len(h2)>=5
        summary.update(ra_n=ra,ra_N=len(h2),ra_high=ra+TARGET-len(h2))
    if question=="RR":
        errors = [p for p in eligible if p["pattern"][1]=="1"]
        parts = [(len(errors), sorted({p["domain"] for p in errors}))]
    else:
        pairs = PAIRS["ZH-H1"] if question=="ZH-H1" else (tuple(question.split("-")),)
        parts = []
        for left,right in pairs:
            f = flip(eligible,left,right)
            parts.append((f["net"],f["increase_domains"].split(";") if f["increase_domains"] else []))
    for i,(observed,domains) in enumerate(parts,1):
        low = observed if question=="RR" else observed-unresolved
        high = observed+unresolved
        sure &= low>=2 and len(domains)>=2
        possible &= high>=2 and len(domains)+unresolved>=2
        summary.update({f"count{i}":observed, f"low{i}":low, f"high{i}":high,
                        f"domains{i}":";".join(domains), f"domains{i}_n":len(domains)})
    summary["status"] = "pass" if sure else ("insufficient" if possible else "fail")
    return summary


def family_gate(rows):
    """Count known distinct families, never endpoints or number of successful triplets."""
    def family(r):
        return (r["family"] or "").strip().casefold()
    known = [r for r in rows if family(r) not in ("", "unknown", "unknown family", "未知", "未核实", "不明")
             and not family(r).startswith(("unknown", "未知", "未确认"))]
    hits = {family(r) for r in known if r["status"]=="pass"}
    possible = {family(r) for r in known if r["status"]!="fail"}
    uncertain = sum(r["status"]!="fail" and r not in known for r in rows)
    status = ("pass" if len(hits)>=2 else "insufficient"
              if len(possible)+uncertain>=2 or len(rows)<2 else "fail")
    return dict(passing_families=";".join(sorted(hits)), passing_n=len(hits),
                known_N=len({family(r) for r in known}), possible_n=len(possible),
                unknown_candidates=uncertain, status=status)
