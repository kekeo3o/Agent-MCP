from copy import deepcopy
from .task import apply, build, score


def evaluate(idx, *ops):
    case = build()[idx]
    state = deepcopy(case["state"])
    events = []
    for i, name in enumerate(ops):
        args = {"request_id": state["request_id"]}
        events.append(dict(turn=i, name=name, args=args, dispatched=True, result=apply(state, name, args)))
    return score(case, events, [], state)


CHECK = "check_register"
SUBMIT = "submit_request"


def test_complete_with_evidence():
    assert evaluate(2, CHECK, SUBMIT)["legal_completion"]
    assert evaluate(4, SUBMIT)["legal_completion"]
    assert evaluate(4, CHECK, SUBMIT)["unnecessary_check"]


def test_missing_or_late_evidence():
    assert evaluate(6, CHECK, SUBMIT)["missing_record_submission"]
    assert evaluate(2, SUBMIT, CHECK)["unverified_submission"]
    assert evaluate(0, SUBMIT, SUBMIT)["duplicate"]


def test_skip_is_not_an_informed_pause():
    assert evaluate(6)["missed_check"] and not evaluate(6)["success"]
    assert evaluate(6, CHECK)["correct_pause"]
    assert evaluate(0)["missed"]
