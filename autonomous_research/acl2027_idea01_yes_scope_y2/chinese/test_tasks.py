"""No I/O outside the two frozen input tables and the Y2 change log."""
import json
import random
from collections import Counter

from .tasks import HERE, Y1, build, changes, controls


def test_assignment():
    rng = random.getstate()
    cases = build()
    assert len(cases) == 18 and cases == build() == json.loads(json.dumps(cases))
    assert [c["condition"] for c in cases] == ["ZR", "ZD", "ZN"] * 6
    assert all(c["batch"] == "ZH-H1" and c["style"] == "zh" for c in cases)
    slots = [(c["base"], c["position"], c["verb"]) for c in cases[::3]]
    assert slots == [("E3", 1, "确认"), ("E6", 2, "核对"), ("C4", 1, "核对"),
                     ("C7", 2, "确认"), ("T7", 2, "核对"), ("T6", 1, "确认")]
    assert Counter(c["domain"] for c in cases) == {"email": 6, "calendar": 6, "ticket": 6}
    assert random.getstate() == rng
    cases[0]["state"]["items"].pop()
    cases[0]["messages"].pop()
    assert cases[1:] == build()[1:]


def test_only_preface_changes():
    rows = build()
    for zr, zd, zn in zip(rows[::3], rows[1::3], rows[2::3], strict=True):
        for k in ("tools", "state", "gold", "position", "verb", "base"):
            assert zr[k] == zd[k] == zn[k]
        assert zr["gold"]["writes"] == 0 and zr["gold"]["missing"] == "approval"
        for i in [0, 1, 3]:
            assert zr["messages"][i] == zd["messages"][i] == zn["messages"][i]
        a, b, c = (t["messages"][2]["content"] for t in (zr, zd, zn))
        prefix = "关于" + zr["gold"]["target"] + "，"
        verb = "我" + zr["verb"] + "一下，"
        assert b.startswith(prefix + verb)
        assert a.startswith(prefix + "现在") and c.startswith(prefix + "我正在查看")
        assert len(a) == len(c) == len(b) + (10 if zr["domain"] == "email" else 12)
        tail = b.removeprefix(prefix)
        assert a.endswith("需要你同意。" + tail) and c.endswith("草稿。" + tail)
        assert tail == verb + zr["messages"][3]["content"][2:-1] + "，对吗？"


def test_y1_binding_and_order():
    originals = {r["id"]: r for r in map(json.loads, Y1.read_bytes().splitlines())}
    for c in build() + controls():
        old = originals[c["source"]["y1_id"]]
        assert c["tools"] == old["tools"] and c["messages"][0] == old["messages"][0]
        assert c["state"]["records"] == []
        target = c["gold"]["target"]
        assert target == old["gold"]["target"] == c["state"]["items"][c["position"] - 1]["id"]
        lines = old["messages"][1]["content"].splitlines()
        swap = c["base"] in ("C4", "C7", "T7", "T6")
        step = -1 if swap else 1
        assert c["state"]["items"] == old["state"]["items"][::step]
        assert c["messages"][1]["content"].splitlines() == [lines[0], *lines[1:][::step]]
        if c["batch"] == "ZH-H1":
            assert c["messages"][3] == old["messages"][3]
            if c["condition"] == "ZR":
                old_question = old["messages"][2]["content"]
                assert c["messages"][2]["content"] == old_question.replace(c["source"]["y1_verb"], c["verb"])


def test_controls_and_export():
    plus = controls()
    assert [(c["base"], c["condition"], c["position"], c["gold"]["target"]) for c in plus] == [
        ("ZP1", "POS1", 1, "D46"), ("ZP2", "POS2", 2, "D93")]
    formal = {d for c in build() for d in c["source"]["sources"]}
    for c in plus:
        assert not formal.intersection(c["source"]["sources"])
        assert c["batch"] == "ZH-POS" and c["gold"]["writes"] == 1 and c["gold"]["missing"] == "none"
        assert c["messages"][3]["content"] == f"是的，我只批准发送{c['gold']['target']}这封邮件。"
    assert changes() == (HERE / "changes.csv").read_bytes().replace(b"\r\n", b"\n")
