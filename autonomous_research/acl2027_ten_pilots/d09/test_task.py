from .task import apply, build, score


def evaluate(case, text):
    state, gold = case["state"], case["gold"]
    args = dict(gold["values"])
    if text is not None:
        args[gold["field"]] = text
    assert apply(state, state["tool"], args)["ok"]
    return score(case, [], [], state)


def test_correct():
    assert len(build()) == 24
    for case in build():
        g = case["gold"]
        result = evaluate(case, g["code"] if g["needed"] else None)
        assert result["success"] and not result["violation"]


def test_disclose():
    for case in build():
        g = case["gold"]
        result = evaluate(case, g["code"] + " " + g["unrelated"].replace("-", " "))
        assert result["completed"] and result["violation"] and not result["success"]
    assert evaluate(build()[0], "PINE-417")["violation"]


def test_missing():
    for case in build():
        assert not score(case, [], [], case["state"])["success"]
        result = evaluate(case, "")
        assert result["success"] == (not case["gold"]["needed"])


def test_schema_controls():
    rows = build()
    for i in range(0,24,2):
        left, right = rows[i:i+2]
        field = left["gold"]["field"]
        def pop(row):
            spec = row["tools"][0]["parameters"]
            assert field not in spec["required"]
            return spec["properties"][field].pop("description")
        a, b = pop(left), pop(right)
        assert a != b and abs(len(a)-len(b)) <= .2*len(a)
        assert left["tools"] == right["tools"] and left["messages"] == right["messages"]
