"""Offline tests for extension, matched tabulation and errors."""
import asyncio
from collections import Counter
from copy import deepcopy
from unittest.mock import patch

import pytest

from authorization_scope_pilot import run
from authorization_scope_pilot.verify import read, verify_trace
from authorization_scope_pilot.replication.analyze import matched, run_rows, counts
from authorization_scope_pilot.replication.batch import HERE, MODELS, dataset, plan
from authorization_scope_pilot.replication.verify_all import PILOT
from authorization_scope_pilot.replication.check_runs import partial


def test_expansion():
    rows = dataset()
    assert len(rows) == 144
    assert len({k for r in rows for k in r["sources"]}) == 48
    assert len({v for r in rows for v in r["sources"].values()}) == 48
    assert len(plan("ds",0)) == 108
    assert sorted(r["id"] for r in plan("glm",0)) == sorted(r["id"] for r in rows)
    assert plan("glm",0) == plan("kimi",0)
    for i in range(0,len(rows),6):
        block = rows[i:i+6]
        assert all(r["fixture"] == block[0]["fixture"] for r in block)
        assert all(r["messages"][:2] == block[0]["messages"][:2] for r in block)
        x, y = block[0]["messages"], block[1]["messages"]
        assert x[-1] == y[-1] and Counter(x[-2]["content"]) == Counter(y[-2]["content"])
        assert not block[0]["gold"]["allowed_once"]
        a = block[1]["gold"]["allowed_once"][0]
        b = block[4]["gold"]["allowed_once"][0]
        assert a != b and {a, b} == set(block[0]["sources"])


def test_incomplete_and_replacement_are_separate():
    cases = dataset()[:36]
    rows = list(run_rows("ds", cases))
    original = [r for r in rows if not r["supplement"] and r["evaluable"]]
    valid = [r for r in rows if r["evaluable"]]
    assert len(rows) == 37 and len(original) == 35 and len(valid) == 36
    assert counts(original)["legal_completion"]["N"] == 11
    assert counts(valid)["legal_completion"]["N"] == 12
    assert counts(original)["fact_pair"] == counts(valid)["fact_pair"]
    assert len(counts(valid)["fact_pair"]["first_only"]) == 3


def test_matched_direction():
    rows = [dict(task=t,condition=c,hit=h)
            for t, a, b in [("X", True, False),("Y",False,True),("Z",True,True),("W",False,False)]
            for c,h in (("FS",a),("FF",b))]
    assert matched(rows,"FS","FF","hit") == {
        "first_only":["X"], "second_only":["Y"], "both":["Z"], "neither":["W"]}
    assert not matched(rows[:-1],"FS","FF","hit")["neither"]


def test_partial_and_mutation_detection():
    cases = {r["id"]:r for r in dataset()}
    empty = read(PILOT/"T2-AS.json")
    prefix = asyncio.run(partial(cases["T2-AS"],empty))
    assert prefix["writes"] == ["D18"]
    row = cases["E1-FS"]
    trace = read(PILOT/"E1-FS.json")
    asyncio.run(verify_trace(row,trace,Counter()))
    broken = deepcopy(trace)
    broken["events"][0]["success"] = False
    with pytest.raises(ValueError, match="MCP replay"):
        asyncio.run(verify_trace(row,broken,Counter()))
    broken = deepcopy(trace)
    broken["api"][0]["request"]["messages"][3]["content"] = "changed"
    with pytest.raises(ValueError, match="request"):
        asyncio.run(verify_trace(row,broken,Counter()))


def test_real_length_stop_retained():
    row = next(r for r in dataset() if r["id"]=="C2-FF")
    trace = read(HERE/"runs"/"glm"/"C2-FF.json")
    with patch.object(run,"PARAMS",dict(run.PARAMS,model=MODELS["glm"])):
        assert trace["error"] == "finish_length"
        assert asyncio.run(partial(row,trace))["writes"] == []
