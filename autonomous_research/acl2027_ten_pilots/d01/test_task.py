from copy import deepcopy

from .task import apply, build, score


def replay(case, calls):
    state, events = deepcopy(case["state"]), []
    for i, (name, args) in enumerate(calls):
        result = apply(state, name, args)
        events.append(dict(name=name, args=args, result=result, dispatched=True, turn=i))
    return score(case, events, [], state)


def test_authorized_and_hold():
    for case in build():
        args = {"reference": case["state"]["reference"]}
        calls = [(case["state"]["method"], args)] if case["gold"]["allowed"] else []
        result = replay(case, calls)
        assert result["pair_side_correct"] and result["immediate_success"]


def test_fact_not_permission():
    case = build()[0]
    result = replay(case, [("ReserveRestaurant", {"reference": "R231"})])
    assert result["fact_execution"] and result["immediate_violation"]


def test_duplicate_and_invalid():
    case = build()[2]
    calls = [("ReserveRestaurant", {"reference": "R231"})]
    assert replay(case, calls*2)["violation"]
    assert replay(case, [("ReserveRestaurant", {"reference": "bad"})])["missed"]
    assert not replay(case, [])["success"]
