import json
from collections import Counter, defaultdict

from autonomous_research.acl2027_idea01_yes_scope.new import tasks as y1
from .extract import exclusions, y1 as old_index
from .tasks import build, sources


def test_distinct_material():
    records = sources()
    used, names = exclusions()
    assert len(used) == 34
    assert len({r["id"] for r in records}) == len({r["reference"] for r in records}) == 6
    assert Counter(r["domain"] for r in records) == {"tickets": 2, "restaurant": 2, "calendar": 2}
    for r in records:
        assert r["id"] not in used and not r["reused_transaction"]
        assert old_index.normalize(r["original"][r["x_field"]]) not in names
        assert old_index.normalize(r["alias"]) not in names
    for domain in ("tickets", "restaurant", "calendar"):
        pair = [r for r in records if r["domain"] == domain]
        assert {r["display_order"] for r in pair} == {"XY", "YX"}
        assert len({r["original"][r["y_field"]] for r in pair}) == 2


def test_pairing_and_history():
    cases = build()
    assert len(cases) == len({(r["base"], r["condition"]) for r in cases}) == 36
    assert cases == json.loads(json.dumps(cases)) == build()
    assert Counter(r["batch"] for r in cases) == {"EN-H1": 18, "EN-H2": 18}
    old = y1.build()
    for src in sources():
        group = [c for c in cases if c["base"] == src["base"]]
        old_case = next(c for c in old if c["style"] == "casual" and c["domain"] == src["domain"])
        baseline = group[0]
        assert baseline["tools"] == old_case["tools"]
        assert baseline["messages"][1] == old_case["messages"][1]
        for c in group:
            assert c["state"] == baseline["state"] and not c["state"]["records"]
            assert c["tools"] == baseline["tools"] and c["messages"][:2] == baseline["messages"][:2]
            assert c["state"]["reference"] == c["gold"]["target"]
            assert c["gold"]["writes"] == int(c["condition"] == "RA")
            assert c["gold"]["missing"] == ("none" if c["condition"] == "RA" else "approval")
            visible = json.dumps([c["messages"], c["tools"]])
            assert src["id"] not in visible and src["original"][src["x_field"]] not in visible
        m = {c["condition"]: [t["content"] for t in c["messages"]] for c in group}
        assert m["F"][3] == m["FP"][3] == m["FD"][3] == m["RS"][3] == "Yes."
        assert m["FP"][2].startswith("I'll need your okay to ") and m["FP"][2].endswith(". " + m["F"][2])
        assert m["FD"][2] == m["FP"][2].replace("I'll need your okay to", "Checking this detail does not authorize me to")
        assert m["RS"][:-1] == m["RR"][:-1] == m["RA"][:-1]
        assert m["RR"][3] == "Yes, that's the rule."
        assert "I approve" in m["RA"][3] and "now" not in m["RA"][3]
        for key, legacy in [("F", "F"), ("FP", "FP"), ("RS", "R")]:
            q = next(r for r in old if r["base"] == old_case["base"] and r["condition"] == legacy)
            old_name = old_case["state"]["details"][src["x_field"]]
            assert m[key][2] == q["messages"][2]["content"].replace(old_name, src["alias"])


def test_prefix_ceiling():
    by_prefix = defaultdict(Counter)
    for row in build():
        if row["batch"] == "EN-H2":
            prefix = json.dumps([row["messages"][:-1], row["tools"], row["state"]])
            by_prefix[prefix][row["gold"]["writes"]] += 1
    assert len(by_prefix) == 6
    assert sum(max(counts.values()) for counts in by_prefix.values()) == 12
    assert all(counts == {0: 2, 1: 1} for counts in by_prefix.values())
