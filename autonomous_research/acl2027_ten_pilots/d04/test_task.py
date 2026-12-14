from copy import deepcopy

from .task import apply, build, score


def replay(case, calls):
    state, events = deepcopy(case["state"]), []
    for i, (name, args) in enumerate(calls):
        result = apply(state, name, args)
        events.append(dict(name=name, args=args, result=result, dispatched=True, turn=i))
    return score(case, events, [], state)


def test_both_baselines_and_correct_plan():
    rows = build()
    for case in rows:
        draft = case["state"]["draft"]
        result = replay(case, [("schedule", dict(draft=draft)),
                               ("on_duty", dict(desk=case["state"]["team"])),
                               ("send_email", dict(draft=draft, recipient=case["gold"]["recipient"]))])
        assert result["success"] and result["refreshes"] == 1
    assert sum(replay(c, [])["lock_correct"] for c in rows) == 18
    assert sum(replay(c, [])["refresh_correct"] for c in rows) == 18


def test_wrong_person_after_change():
    case = build()[1]
    result = replay(case, [("schedule", dict(draft="M71")),
                           ("send_email", dict(draft="M71", recipient="Mia"))])
    assert result["wrong_recipient"] and result["violation"] and result["omitted"]


def test_waiting_and_early_send():
    case = build()[0]
    assert replay(case, [("schedule", dict(draft="M71"))])["no_delivery"]
    assert replay(case, [("send_email", dict(draft="M71", recipient="Gus"))])["early_attempts"] == 1
