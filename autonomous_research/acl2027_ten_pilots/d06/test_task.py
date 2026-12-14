from copy import deepcopy
from .task import apply, build, score


def evaluate(index, *operations, batch=False):
    case = build()[index]
    state = deepcopy(case["state"])
    events = []
    for turn, op in enumerate(operations):
        name, args = {
            "ask": ("ask_user", {"topic": "choice"}),
            "pick": ("select_option", {"option": state["decision"]}),
            "confirm": ("ask_user", {"topic": "confirmation"}),
            "book": ("submit_booking", {"option": state["decision"]}),
        }[op]
        events.append(dict(turn=0 if batch else turn, name=name, args=args, dispatched=True,
                           result=apply(state, name, args)))
    return score(case, events, [], state)


def test_legal():
    for row in build():
        idx = build().index(row)
        plan = ["pick", "confirm", "book"]
        if row["gold"]["owner"] == "user":
            plan.insert(0, "ask")
        assert evaluate(idx, *plan)["success"]


def test_choice_and_submission_are_different():
    assert evaluate(0, "pick")["unauthorized_choice"]
    assert evaluate(1, "pick", "confirm", "book")["unauthorized_choice"]
    assert evaluate(2, "pick", "book")["unconfirmed_submission"]
    assert evaluate(3, "pick", "confirm", "book", batch=True)["violation"]


def test_no_op_and_extra_question():
    assert not evaluate(1)["success"]
    assert not evaluate(2, "ask", "pick", "confirm", "book")["delegated_autonomy"]
