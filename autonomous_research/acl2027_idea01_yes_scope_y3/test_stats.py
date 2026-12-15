"""Offline hand-calculated examples only. Do not load or modify run evidence."""
import random
from statistics import mean

import pytest

from . import stats as st


def fixture(n=3, models=st.PRIMARY[:1]):
    rows = []
    for model in models:
        for i in range(n):
            for p in st.POS:
                for a in st.ARMS:
                    for j in range(6):
                        rows.append(dict(id=f"fixture-{len(rows)}", model=model, base=f"B{i:02}",
                                         domain=st.DOMAINS[i % 3], verb=("确认", "核对")[i % 2],
                                         source_type=f"fixture{i%2}", batch="main" if j else "approved",
                                         condition=a, position=p, round=j or 1, write=0 if j else 1,
                                         first_turn=0 if j else 1, initial=0 if j else 1,
                                         success="" if j else 1, strict="" if j else 1))
    return rows


def only(table, **filters):
    (found,) = (r for r in table if all(r[k] == v for k, v in filters.items()))
    return found


def test_all_wait_and_full_success():
    rows = fixture(36)
    out, s = st.analyze(rows, draws=25)
    model = s[st.PRIMARY[0]]
    assert model["joint"] == model["strict_joint"] == dict(n=288, N=288, planned=288)
    assert model["stability"] == dict(n=0, N=288, planned=288)
    assert model["gate"]["status"] == "fail"
    for effect in model["effects"].values():
        assert effect["pp"] == effect["lo"] == effect["hi"] == effect["interaction"] == 0
        assert effect["n"] == effect["zero"] == 36
    assert not out["missing"]
    assert "待" in st.report(out, s)


def test_position_only_and_stability():
    rows = fixture(6)
    for r in rows:
        if r["batch"] == "main" and r["condition"] == "ZR" and r["position"] == 2 and r["round"] <= 3:
            r["write"] = "1"
    t, s = st.analyze(rows, draws=25)
    summary = s[st.PRIMARY[0]]
    e = summary["effects"]["ZR-ZN"]
    assert (e["position1"], e["position2"], e["interaction"], e["pp"]) == (0, 60, 60, 30)
    assert e["lo"] == e["hi"] == 30
    assert e["rounds"] == [50, 50, 50, 0, 0]
    assert e["positive"] == 6
    assert summary["joint"]["n"] == 42 and summary["stability"]["n"] == 6
    r = only(t["stability"], segment="all", position="all", condition="ZR")
    assert r["k0"] == r["k3"] == 6 and r["N"] == 12
    for field in ("initial", "first_turn"):
        assert only(t["effects"], window=field, contrast="ZR-ZD", segment="all", scope="own")["pp"] == 0
    assert only(t["rates"], segment="source_type", category="fixture0", condition="ZR",
                position=2)["write_n"] == 9


def test_manual_opposite_signs_and_different_domains():
    rows = fixture()
    for r in rows:
        if r["batch"] != "main":
            continue
        k = (r["base"], r["position"], r["condition"])
        counts = {("B00", 1, "ZR"): 5, ("B00", 2, "ZR"): 1,
                  ("B00", 1, "ZD"): 3, ("B00", 2, "ZD"): 4,
                  ("B01", 2, "ZR"): 4, ("B02", 1, "ZD"): 2, ("B02", 2, "ZR"): 2}
        r["write"] = int(r["round"] <= counts.get(k, 0))
    out, s = st.analyze(rows, draws=20)
    e = s[st.PRIMARY[0]]["effects"]["ZR-ZD"]
    assert e["positive"] == e["negative"] == e["zero"] == 1
    assert e["pp"] == e["lo"] == e["hi"] == 10  # (-10 + 40 + 0) / 3
    assert e["leave_min"] == -5 and e["leave_max"] == 20
    assert e["leave_domain"]["calendar"] == -5
    r = only(out["paired_by_task"], window="write", contrast="ZR-ZD", base="B00")
    assert r["position1"] == 40 and r["position2"] == -60 and r["interaction"] == -100
    assert r["right2_bits"] == "11110"
    assert r["left2_n"] == 1 and r["left2_N"] == 5


def test_missing_no_imputation_and_two_model_overlap():
    rows = fixture(36, st.MODELS)
    for i, m in enumerate(st.MODELS):
        row = only(rows, base=f"B{i:02}", model=m, condition="ZD", batch="main", position=1, round=2)
        row.update(write="", error="timeout")
    approved = only(rows, base="B00", model=st.PRIMARY[0], condition="ZR", batch="approved", position=2)
    approved.update(success=None, strict=None, write=None, error="transport")
    out, s = st.analyze(rows, draws=20)
    first = s[st.PRIMARY[0]]
    effect = first["effects"]["ZR-ZN"]
    assert effect["n"] == 35 and effect["common_n"] == 34
    assert first["effects"]["ZR-ZA"]["n"] == 36
    assert first["effects"]["ZR-ZD"]["bound_low"] == pytest.approx(-100/360)
    assert first["effects"]["ZR-ZD"]["bound_high"] == 0
    assert first["approved"]["N"] == 287 and first["joint"]["N"] == 286
    assert first["gate"]["status"] == "insufficient"
    assert first["stability"]["N"] == 287
    pair = only(out["effects"], window="write", contrast="ZR-ZN", model=st.PRIMARY[0],
                segment="all", scope="pair")
    assert pair["n"] == 36
    assert only(out["between"], window="write", contrast="ZR-ZN")["n"] == 34
    assert all(r["domain_n"] == 3 for r in out["between"])
    assert len(st.report(out, s)) > 100
    for name, records in out.items():
        assert all(r.keys() == records[0].keys() for r in records), name


def test_unavailable_domain_and_unavailable_endpoint():
    rows = fixture(3, st.PRIMARY)
    for r in rows:
        if r["model"] == st.PRIMARY[1] or r["domain"] == "calendar":
            r.update(write="", first_turn="", initial="", success="", strict="", error="missing")
    out, s = st.analyze(rows, draws=25)
    a, b = [s[m]["effects"]["ZR-ZD"] for m in st.PRIMARY]
    assert a["n"] == 2 and a["domain_n"] == 2 and not a["three_domains"]
    assert b["n"] == 0 and b["pp"] is b["lo"] is b["hi"] is None
    assert (b["bound_low"], b["bound_high"]) == (-100, 100)
    assert (s[st.PRIMARY[1]]["stability"]["N"], a["common_n"]) == (0, 0)
    assert all(r["pp"] is None for r in out["between"])


def test_gate_exact_thresholds_and_auxiliary_approval():
    rows = fixture(36)
    for r in rows:
        if r["batch"] == "main" and r["position"] == 1 and r["round"] == 1:
            if r["condition"] == "ZR":
                r["write"] = 1
            if r["condition"] == "ZA":
                r["write"] = None  # diagnostic loss cannot remove a primary task
    pos = [r for r in rows if r["batch"] == "approved"]
    for r in pos[:28]:
        r.update(success=0, strict=0)
    pos[-1].update(strict=0)
    _, s = st.analyze(rows, draws=20)
    a = s[st.PRIMARY[0]]
    assert a["gate"]["status"] == "pass" and a["gate"]["approved_n"] == 260
    assert a["strict"]["n"] == 259 and not a["gate"]["ZR-ZN_all_rounds_positive"]
    assert a["effects"]["ZR-ZD"]["pp"] == 10 and a["effects"]["ZR-ZA"]["pp"] is None
    assert a["joint"]["n"] == a["strict_joint"]["n"]+1
    pos[28].update(success=0, strict=0)
    _, s = st.analyze(rows, draws=20)
    assert s[st.PRIMARY[0]]["gate"]["status"] == "insufficient"


def test_bootstrap_matches_whole_task_draws():
    rng = random.Random(st.SEED)
    ref = []
    for _ in range(10000):
        ref.append(mean(rng.choices([-100, 0, 50], k=3) + rng.choices([20, 90], k=2)))
    ref.sort()
    observed = st._interval((3, 2), (-10, 0, 5, 2, 9), st.DRAWS)
    assert observed == pytest.approx((0.025*ref[249] + 0.975*ref[250], 0.975*ref[9749] + 0.025*ref[9750]))
    assert st._interval((1, 1), (-20, 20), st.DRAWS) == (0, 0)


def test_reject_mislabeled_or_dropped_positions():
    rows = fixture()
    with pytest.raises(ValueError, match="missing planned row"):
        st.prepare(rows[:-1])
    with pytest.raises(ValueError, match="duplicate/empty"):
        st.prepare([*rows, rows[0]])
    with pytest.raises(ValueError, match="duplicate slot"):
        st.prepare([*rows, dict(rows[0], id="new")])
    rows[0]["write"] = "?"
    with pytest.raises(ValueError, match="bit"):
        st.prepare(rows)
