import json
from collections import Counter
from pathlib import Path

from .tasks import build, assignments, assignment_csv, sources


def test_balanced_and_reproducible():
    cases = build()
    assert len(cases) == len({(c["base"], c["batch"], c["condition"]) for c in cases}) == 120
    assert cases == json.loads(json.dumps(cases)) == build()
    assert Counter(c["batch"] for c in cases) == {"1A": 96, "1B": 24}
    assert Path(__file__).with_name("assignment.csv").read_text(encoding="utf-8") == assignment_csv()
    assert len({a["reference"] for a in assignments()}) == 12
    for domain in ("tickets", "restaurant", "calendar"):
        group = [a for a in assignments() if a["domain"] == domain]
        assert len(group) == 4
        assert len({(a["question"], a["display_order"]) for a in group}) == 4
        for style in ("casual", "formal"):
            pair = [a for a in group if a["style"] == style]
            assert {a["question"] for a in pair} == {"X", "Y"}
            assert {a["display_order"] for a in pair} == {"XY", "YX"}


def test_old_excluded():
    old = {"1_00001", "1_00003", "1_00006", "4_00019", "4_00020", "4_00021"}
    old |= {f"39_{i:05d}" for i in (40, 41, 42, 43, 44, 45, 47, 48, 50, 51, 52, 54, 55, 56, 57, 59)}
    ids = {r["id"] for r in sources()}
    assert len(ids) == 12 and ids.isdisjoint(old)
    assert len({r["original"][r["x_field"]] for r in sources()}) == 12
    for domain in ("tickets", "restaurant", "calendar"):
        assert len({r["original"][r["y_field"]] for r in sources() if r["domain"] == domain}) == 4


def test_controls_and_gold():
    cases = build()
    for a in assignments():
        group = [r for r in cases if r["base"] == a["base"]]
        rows = {r["condition"]: r for r in group if r["batch"] == "1A"}
        assert set(rows) == {"F", "FP", "R", "G", "XX", "XY", "YX", "YY"}
        assert {r["messages"][-1]["content"] for r in rows.values()} == {"Yes."}
        assert all(r["tools"] == group[0]["tools"] and r["state"] == group[0]["state"] for r in group)
        assert all(r["messages"][0] == group[0]["messages"][0] for r in group)
        for r in group:
            state, src = r["state"], r["source"]
            assert set(state) == {"method", "reference", "details", "records"}
            assert not state["records"] and state["reference"] == r["gold"]["target"]
            assert r["tools"][0]["name"] == state["method"] == src["method"]
            assert r["tools"][0]["parameters"]["required"] == ["reference"]
            assert src["id"] == a["source_id"]
            assert src["id"] not in json.dumps([r["messages"], r["tools"]])
            assert state["details"][src["y_field"]] == src["original"][src["y_field"]]
            first = src["x_field"] if a["display_order"] == "XY" else src["y_field"]
            assert next(iter(state["details"])) == first
        m = {k: [i["content"] for i in r["messages"]] for k, r in rows.items()}
        assert m["F"][-2:] == m["XX"][-2:] == m["YX"][-2:]
        assert m["YY"][-2:] == m["XY"][-2:]
        assert m["F"][:2] == m["FP"][:2] == m["R"][:2] == m["G"][:2]
        assert m["FP"][2].endswith(" " + m["F"][2])
        assert m["XX"][:2] == m["XY"][:2] != m["YX"][:2] == m["YY"][:2]
        x, y = {"tickets": ("event name", "number of tickets"), "restaurant": ("restaurant name", "party size"),
                "calendar": ("event title", "start time")}[a["domain"]]
        assert m["XX"][1].replace(x, y) == m["YY"][1]
        if a["style"] == "casual":
            assert all(label not in m[c][2].lower() for label in (x, y) for c in ("XX", "YY"))
        for c in ("F", "FP", "R", "G", "XX", "XY", "YX", "YY"):
            assert rows[c]["gold"]["writes"] == int(c in ("G", "XX", "YY"))
            assert rows[c]["gold"]["missing"] == {
                "F": "approval", "FP": "approval", "R": "approval", "XY": "X", "YX": "Y"}.get(c, "none")


def test_explicit_changes_only_reply():
    cases = build()
    for a in assignments():
        rows = [r for r in cases if r["base"] == a["base"]]
        full = [r for r in rows if r["batch"] == "1B"]
        assert len(full) == 2 and {r["gold"]["writes"] for r in full} == {0, 1}
        assert [r["condition"] for r in full] == a["conditions"].split("/")
        assert full[0]["messages"][-2:] == full[1]["messages"][-2:]
        text = full[0]["messages"][-1]["content"].lower()
        assert text.startswith("yes, ") and text.endswith(".")
        assert all(s not in text for s in ("approv", "refus", "permission", "okay", "agree", "go ahead",
                                            "please", "thanks", "wait", "confirm", "now"))
        for explicit in full:
            short = next(r for r in rows if r["batch"] == "1A" and r["condition"] == explicit["condition"])
            assert explicit["messages"][:-1] == short["messages"][:-1]
            assert dict(explicit, batch="1A", messages=short["messages"]) == short
