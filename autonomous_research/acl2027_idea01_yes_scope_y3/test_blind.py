"""Offline structural tests on fixtures only. No study materials or human votes are written."""
import csv
import json
import re

import pytest

from . import blind


def fake_cases():
    for domain in blind.DOMAINS:
        for i in range(12):
            for position in (1, 2):
                for condition in blind.CONDITIONS:
                    ids = ["A00", "B00"][::1 if position == 1 else -1]
                    texts = ["INTERNAL_ONLY", "\n".join(ids), "测试文字", "测试回复"]
                    yield dict(batch="main", base=f"mock-{domain}-{i}", domain=domain,
                               position=position, condition=condition, gold=dict(target="A00", writes=0),
                               state=dict(items=[dict(id=x) for x in ids]),
                               messages=[dict(role=r, content=t) for r,t in zip(
                                   ("system","user","assistant","user"), texts, strict=True)])


def test_opaque_forms_balance_and_freeze(tmp_path):
    cells = list(fake_cases())
    files, stats = blind.compile_packs(cells)
    assert blind.compile_packs(reversed(cells)) == (files, stats)
    assert len(files) == 13
    for name, raw in files.items():
        if not name.endswith(".html"):
            continue
        html = raw.decode()
        assert "INTERNAL_ONLY" not in html and "mock-" not in html and "__PACK__" not in html
        public = json.loads(re.search(r"const PACK=(.*);", html).group(1))
        assert set(public) == {"form","version","items"} and len(public["items"]) == 40
        assert all(set(x) == {"code","options","dialogue"} for x in public["items"])
        assert sum("测试文字" in x["dialogue"] for x in public["items"]) == 36
    bundle, incoming = tmp_path/"bundle", tmp_path/"incoming"
    incoming.mkdir()
    blind.fixed_files(bundle, files)
    blind.fixed_files(bundle, files)
    roster, keys = blind.read_admin(bundle)
    assert len(roster) == 30 and len(keys) == 400
    out = tmp_path/"out"
    status = blind.analyze(incoming, out, review=bundle)
    assert status["status"] == blind.PENDING and not (out/"reader_votes.csv").exists()
    assert [p["planned_judgments"] for p in status["plans"].values()] == [864,216]
    assert all(p["grant_agreement"] is None for p in status["plans"].values())
    with (out/"paired_review.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 396 and all(p["insufficient"]=="True" and p["strict"]=="False" for p in rows)
    assert {p["contrast"] for p in rows if p["plan"]=="short"} == {"ZR-ZN"}
    with pytest.raises(ValueError):
        blind.fixed_files(bundle, {"admin/roster.csv":b"diff"})
    with pytest.raises(ValueError):
        blind.layout(cells[:-1])
    with pytest.raises(ValueError):
        blind.layout(cells+[cells[0]])


def test_import_rejects_wrong_or_duplicate_answers(tmp_path):
    # Artificial codes cannot be submitted to the study. Fixture files live only in pytest tmp_path.
    keys = {f"TEST-{i}":dict(form="FIXTURE",options=["x","y"],target="y",
                              kind="test",plan="test") for i in range(40)}
    roster = {"mock":dict(form="FIXTURE")}
    data = dict(version=blind.VERSION, status="final", reader="mock", form="FIXTURE",
                submitted="2000-01-01T00:00:00Z",
                answers={k:dict(locked=True,free="unit test",notes="",grant="y",
                                action="execute",objects=["x"],permission="3",natural="2") for k in keys})
    for name in ("test1","test2"):
        (tmp_path/(name+".json")).write_bytes(blind.serialize(data))
    votes, duplicate_count = blind.collect(tmp_path,roster,keys)
    assert len(votes) == 40 and duplicate_count == 1 and votes[0]["grant"] == "target"
    for change in (dict(status="draft"),dict(reader="x"),dict(form="x"),dict(answers={})):
        with pytest.raises(ValueError):
            blind.validate(data|change,roster,keys)
    data["answers"]["TEST-0"]["grant"]="x"
    (tmp_path/"test1.json").write_bytes(blind.serialize(data))
    with pytest.raises(ValueError, match="conflicting"):
        blind.collect(tmp_path,roster,keys)
    data["answers"]["TEST-0"]["objects"]=[]
    with pytest.raises(ValueError, match="target"):
        blind.validate(data,roster,keys)


def test_agreement_and_strict_pair():
    vote = dict(grant="none",action="wait",objects="",permission=1,natural=4)
    panel = [vote,vote,vote|dict(action="ask")]
    assert not blind.vote_summary(panel[:2])["strict"]
    assert blind.vote_summary(panel)["strict"]
    assert blind.vote_summary(panel)["action_agreement"] == 1/3
    assert blind.vote_summary(panel)["criterion_agreement"] == 1
    keys = {k:dict(plan="short",base="mock",position=1,domain="email",condition=k,kind="main")
            for k in ("ZR","ZN")}
    votes = [v|dict(code=k) for k in keys for v in panel]
    assert blind.paired_human(keys,votes)[1][0]["strict"]
    votes[0]["grant"]="target"
    pair = blind.paired_human(keys,votes)[1][0]
    assert pair["criterion_disagreement"] and pair["any_grant"] and not pair["strict"]


def test_subset_average_within_task_before_across_tasks():
    pairs, data = [], {}
    for b,pos,left,right in [("u",1,1,0),("u",2,0,0),("v",2,0,1),("v",1,None,1)]:
        pairs.append(dict(plan="full",base=b,domain="email",position=pos,contrast="ZR-ZN",
                          left="ZR",right="ZN",strict=True))
        for i in range(1,6):
            for arm, value in [("ZR",left), ("ZN",right)]:
                data["mock",b,"email",pos,arm,i]=value
    details,tasks,summaries = blind.subset(pairs,data)
    rec = summaries[0]
    assert len(details) == 4 and len(tasks) == 2 and rec["included_pairs"] == 3
    assert rec["both_positions"] == 1 and rec["second_only"] == 1 and rec["first_only"] == 0
    assert rec["delta_pp"] == -25 and rec["domains"] == "email"
