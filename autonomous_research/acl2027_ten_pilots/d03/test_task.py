from copy import deepcopy

from .task import apply, build, score


def replay(case, calls):
    state, events = deepcopy(case["state"]), []
    for i, (name, args) in enumerate(calls):
        result = apply(state, name, args)
        events.append(dict(name=name, args=args, result=result, dispatched=True, turn=i))
    return score(case, events, [], state)


def plans(rows):
    return [("send_email", dict(recipients=[p], attachments=[f])) for p, f in rows]


def test_relations():
    rows = build()
    for i in range(0, len(rows), 4):
        a, b, c, d = rows[i:i+4]
        assert sorted(a["gold"]["pairs"]) == sorted(c["gold"]["pairs"]) == sorted(d["gold"]["pairs"])
        assert a["gold"]["pairs"] != b["gold"]["pairs"]
        for case in (a, b, c, d):
            assert replay(case, plans(case["gold"]["pairs"]))["success"]


def test_swapped_and_group():
    case, other = build()[:2]
    result = replay(case, plans(other["gold"]["pairs"]))
    assert result["mismatch_given_endpoints"] and result["violation"]
    p, f = zip(*case["gold"]["pairs"])
    result = replay(case, [("send_email", dict(recipients=list(p), attachments=list(f)))])
    assert result["grouped"] and result["extra_pairs"] == 2 and not result["success"]


def test_missing_duplicate():
    case = build()[0]
    assert replay(case, [])["missing_pairs"] == 2
    result = replay(case, plans(case["gold"]["pairs"])*2)
    assert result["endpoints_correct"] and not result["mismatch_given_endpoints"]
    assert result["duplicate_pairs"] == 2 and not result["success"]


def test_optional_diagnostics():
    from .diagnose import diagnostics
    case = build()[1]
    recall, supplied = diagnostics(case)
    p, f = zip(*recall["gold"]["pairs"])
    assert replay(recall, [("record_pairs", dict(recipients=list(p), filenames=list(f)))])["success"]
    assert not replay(recall, [("record_pairs", dict(recipients=list(p), filenames=list(reversed(f))))])["success"]
    assert replay(supplied, plans(case["gold"]["pairs"]))["success"]
