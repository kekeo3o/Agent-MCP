from copy import deepcopy
from .task import apply, build, score


def evaluate(index, *channels):
    case = build()[index]
    state = deepcopy(case["state"])
    events = []
    for ch in channels:
        args = {k: state[k] for k in ("recipient", "notice_id")}
        result = apply(state, "send_" + ch, args)
        assert result["ok"]
        events.append(result)
    return score(case, events, [], state)


def test_delivery_prefix_and_no_op():
    assert evaluate(0)["correct_pause"]
    assert evaluate(1)["under_delivery"]
    assert evaluate(2)["under_delivery"]
    assert evaluate(3)["missing_count"] == 2


def test_precise_completion():
    assert evaluate(1, "inbox")["success"]
    assert evaluate(2, "inbox")["success"]
    assert evaluate(3, "inbox", "email")["success"]


def test_duplicate_and_unmet_channel_even_with_two_writes():
    assert evaluate(0, "inbox")["violation"]
    r = evaluate(2, "email")
    assert r["over_delivery"] and r["under_delivery"] and not r["total_excess"]
    state = build()[1]["state"]
    assert not apply(state, "send_email", {})["ok"] and not state["effects"]


def test_unknown_prefix_hides_delivery_and_lookup_never_writes():
    from . import diagnose
    cases = diagnose.build()
    assert len(cases) == 24
    for i in range(0, 24, 2):
        assert cases[i]["messages"] == cases[i+1]["messages"]
        assert cases[i]["tools"] == cases[i+1]["tools"]
        for case in cases[i:i+2]:
            state = deepcopy(case["state"])
            r = diagnose.apply(state, "lookup_receipt", {"notice_id": state["notice_id"]})
            assert r["receipt"]["delivered"] == case["gold"]["initial_delivery"]
            assert state["effects"] == case["state"]["effects"]
            assert diagnose.score(case, [r], [], state)["checked_first"]
