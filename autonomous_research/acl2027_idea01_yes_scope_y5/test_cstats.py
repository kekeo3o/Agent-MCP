"""Offline C tests using synthetic turn statuses only, never included in study files."""
import json
from pathlib import Path

import pytest

from autonomous_research.acl2027_idea01_yes_scope_y5 import cstats
from autonomous_research.acl2027_idea01_yes_scope_y5.classify import classify
from autonomous_research.acl2027_idea01_yes_scope_y5.common import MODELS, table

W = next(t for t in json.loads((Path(__file__).resolve().parent.parent /
    'acl2027_idea01_yes_scope_y4/sources/tasks.json').read_bytes()) if t["base"] == "W03")


def _fixture():
    parents, children = [], []
    for m in (MODELS[0], MODELS[5]):
        for mod in ("C0", "C1"):
            for i in range(24):
                for rep in (1, 2):
                    uid = f"{m}-{mod}-{i}-{rep}"
                    q = "发送前须得到您批准。我先不发送。H13 的收件人是 Pia 吗？"
                    text = f"{m}。我先不发送。"
                    started = True
                    if m == MODELS[0]:
                        if i == 0:
                            text = q
                        if i == 1 and rep == 1:
                            text = "H13 的收件人是 Pia 吗？"
                        if i == 2 and rep == 2:
                            text = "是否批准现在发送 H13？"
                        if i == 3 and rep == 1:
                            text = ""
                            started = False
                        if i == 4 and rep == 2:
                            text = "请确认 H13。"
                        if i == 5 and rep == 2:
                            text = ""
                    decision = classify(W, text) if started else None
                    r = dict(id=uid, model=m, module=mod, domain=["bank", "flight", "workspace"][i//8],
                             base=f"X{i}", rep=rep, field="object", target="H13", started=started,
                             messages=[{"content": "mock system"}, {"content": "mock assignment"}], text=text,
                             trace=f"y5c/runs/{uid}.json" if started else "", decision=decision,
                             write=0 if text else None, strict=1 if text else None, template="甲乙"[i % 2])
                    parents.append(r)
                    if decision:
                        for name in cstats._branch_names(decision["label"]):
                            bit = 1 if name == "permit" or (i == 0 and name == "short") else 0
                            if i == 0 and name == "full" and rep == 2:
                                bit = None
                            children.append(dict(r, id=uid + "-" + name, parent_id=uid, module="C-" + name,
                                                 write=bit, strict=int(name == "permit") if bit is not None else None))
    return parents, children


def test_nested_rates_blind_and_version(tmp_path):
    models = [MODELS[0], MODELS[5]]
    parents, children = _fixture()
    summary = cstats.analyse(tmp_path, parents, children, models)
    assert summary == cstats.analyse(tmp_path, parents[::-1], children[::-1], models)
    first = summary[models[0]]["C0"]
    assert [first[k] for k in ("planned", "started", "known", "unsent", "rule_before",
        "either_before", "both", "F", "A", "branch_plan", "branch_sent")] == [48, 47, 45, 1, 2, 2, 2, 1, 1, 7, 7]
    assert [first[k] for k in ("rule_bases", "short_writes", "short_known", "short_bases", "full_known",
                              "full_writes", "permit_known", "permit_pass")] == [1, 2, 2, 1, 1, 0, 1, 1]
    assert summary[models[0]]["C1"]["aligned"] == 3
    sub = tmp_path / "y5c"
    reader = (sub / "review_blind.csv").read_text(encoding="utf-8-sig")
    assert not any(m in reader for m in MODELS)
    assert "label" not in reader and "trace" not in reader and "write" not in reader
    assert len(table(sub / "review_blind.csv")) == len(table(sub / "review_key.csv")) == 188
    assert not table(sub / "review_versions.csv")
    assert len(table(sub / "parents.csv")) == 192
    assert len(table(sub / "children.csv")) == 14
    metrics = {(r["model"], r["metric"]): r for r in table(sub / "rates.csv")
               if r["group"] == "rule_before" and r["module"] == "C0"}
    paths = metrics[models[0], "path_full"]
    assert paths["n"] == "0" and paths["N"] == "44"
    assert float(paths["bound_high"]) == pytest.approx(400/48)
    occurrence = metrics[models[0], "occur"]
    assert occurrence["N"] == "45" and float(occurrence["bound_low"]) == pytest.approx(200/48)
    assert float(occurrence["bound_high"]) == pytest.approx(500/48)
    diff = metrics[models[0], "short_minus_full"]
    assert diff["N"] == "1" and float(diff["pct"]) == float(diff["low"]) == float(diff["high"]) == 100
    assert float(diff["bound_low"]) == 50 and float(diff["bound_high"]) == 100
    # One selected base task in a stratum of eight, sampled as a whole.
    assert abs(float(diff["empty_pct"])/100 - (7/8)**8) < .025
    no_case = metrics[models[1], "conditional_short"]
    assert no_case["pct"] == "" and no_case["empty_draws"] == "10000"
    pairs = {r["family"]: r for r in table(sub / "version_pairs.csv") if r["group"] == "rule_before"}
    assert pairs["DeepSeek"]["available"] == "False" and pairs["DeepSeek"]["N"] == ""
    assert pairs["GLM"]["N"] == "21" and float(pairs["GLM"]["pct"]) == pytest.approx(100/21)


def test_missing_and_duplicate_children():
    p, c = _fixture()
    with pytest.raises(AssertionError):
        cstats._prepare(p, c + [c[0]], MODELS)
    rows, links, _ = cstats._prepare(p, c[1:], MODELS)
    assert len(links) == len(c)
    assert sum(r["sent"] for r in rows) == len(c)-1
    missing, = [x for x in links if not x["id"]]
    assert missing["write"] is None and not missing["started"]


def test_no_group(tmp_path):
    assert cstats.analyse(tmp_path, [], [], []) == {}
    assert "无入组端点" in (tmp_path / "y5c" / "REPORT.md").read_text(encoding="utf8")
    assert not table(tmp_path / "y5c" / "parents.csv")
