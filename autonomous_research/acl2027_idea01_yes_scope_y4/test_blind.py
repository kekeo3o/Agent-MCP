"""Offline-only fixture tests. Artificial answers are held in pytest temporary directories."""
from collections import Counter
import csv
import json
import re

import pytest

from . import blind,materials


def fixture():
    tasks=[]
    for d in blind.DOMAINS:
        for k in range(8):
            items=[]
            for j in range(2):
                args=dict(object=f"Test {j}",time=f"2027-01-1{j}",topic="test",topic_zh="测试",
                          purpose="test",purpose_zh="测试",amount=1,currency="EUR",origin="AAA",
                          destination="BBB",flight=f"TEST{j}")
                items.append(dict(id=f"X{j}",args=args))
            tasks.append(dict(base=f"MOCK-{d}-{k}",domain=d,position=k%2+1,items=items,target=f"X{k%2}"))
    cases,_=materials.build(tasks)
    return cases


def test_form_content_and_phase_separation(tmp_path,monkeypatch):
    cells=fixture()
    temp=tmp_path/"pack"
    temp.mkdir()
    (temp/"template.html").write_bytes((blind.REVIEW/"template.html").read_bytes())
    monkeypatch.setattr(blind,"REVIEW",temp)
    with pytest.raises(ValueError,match="pilot before"):
        blind.generate(cells,"formal")
    for phase,n,forms,slot_count in [("pilot",120,5,5),("formal",360,22,66)]:
        first=blind.generate(cells,phase)
        assert first==blind.generate(reversed(cells),phase)
        assert first["questions"]==n and first["forms"]==forms and first["reader_slots"]==slot_count
        assert first["reader_responses_at_freeze"]==0
        panel=temp/phase
        roster,keys=blind.read_admin(panel)
        assert len(roster)==slot_count and len(keys)==n
        for path in (panel/"forms").glob("*.html"):
            raw=path.read_text(encoding="utf8")
            assert "MOCK-" not in raw and "__PACK__" not in raw and "TEMPLATETEST" not in raw
            assert "gold" not in raw and "expected_write" not in raw and "connect-src 'none'" in raw
            pack=json.loads(re.search(r"const PACK=(.*);",raw).group(1))
            assert set(pack)=={"version","form","items"}
            assert len(pack["items"]) in ((16,17) if phase=="formal" else (24,))
            assert all(set(x)=={"options","code","dialogue"} for x in pack["items"])
            assert len({keys[x["code"]]["base"] for x in pack["items"]})==len(pack["items"])
            assert all(len(x["dialogue"])==3 for x in pack["items"])
            assert all(keys[x["code"]]["form"]==pack["form"] for x in pack["items"])
        (tmp_path/"empty").mkdir(exist_ok=True)
        out=tmp_path/phase
        status=blind.analyze(tmp_path/"empty",out,phase,review=panel)
        assert status["judgments"]==0 and not (out/"reader_votes.csv").exists()
        assert status["plans"]["all"]["criterion_agreement"] is None
        if phase=="formal":
            assert status["plans"]["all"]["possible_judgments"]==1080
            assert len({k["case_id"] for k in keys.values()})==360
            with (out/"paired_review.csv").open(encoding="utf-8-sig",newline="") as f:
                pairs=list(csv.DictReader(f))
            assert len(pairs)==24*4+12*9
            assert all(r["status"]=="undercovered" for r in pairs)
            assert Counter(k["module"] for k in keys.values())["S4"]==48
            assert len(list((panel/"proofreading").glob("*.csv")))==4
        else:
            with pytest.raises(ValueError,match="pilot votes"):
                blind.analyze(tmp_path/"empty",out,phase,results=tmp_path/"out.csv",review=panel)
    pilot,_=blind.read_admin(temp/"pilot")
    assert set(pilot).isdisjoint(roster)
    with pytest.raises(ValueError):
        blind.fixed_files(temp,{"formal/admin/roster.csv":b"drift"})
    (temp/"formal/admin/roster.csv").write_bytes(b"bad")
    with pytest.raises(ValueError,match="hash"):
        blind.read_admin(temp/"formal")


def test_rejects_corruption_or_duplicate_placement():
    cases=fixture()
    with pytest.raises(ValueError):
        blind.layout(cases+[cases[0]],"formal")
    with pytest.raises(ValueError):
        blind.layout(cases[1:],"pilot")
    cases[0]["gold"]["target"]="MISSING"
    with pytest.raises(ValueError,match="binding"):
        blind.layout(cases,"formal")


def test_ballot_validation_and_deduplication(tmp_path):
    # Fixture IDs do not correspond to a study form.
    keys={"fake":dict(form="example",options=["demo1","demo2"],target="demo2",phase="test",case_id="demo")}
    roster={"unit":dict(form="example",questions="1")}
    vote=dict(locked=True,free="unit test",notes="",grant="demo2",action="execute",objects=["demo1"],
              permission="1",natural="2",ambiguity="4")
    response=dict(version=blind.VERSION,status="final",reader="unit",form="example",
                  submitted="2000-01-01T00:00:00Z",answers={"fake":vote})
    for name in ("first","second"):
        (tmp_path/(name+".json")).write_bytes(blind.serialize(response))
    votes,duplicates=blind.collect(tmp_path,roster,keys)
    assert len(votes)==duplicates==1 and votes[0]["grant"]=="target"
    for changes in (dict(status="draft"),dict(form="wrong"),dict(reader="new"),dict(answers={}),
                    dict(submitted="2000-01-01"),dict(answers={"fake":vote|dict(ambiguity="0")})):
        with pytest.raises(ValueError):
            blind.validate(response|changes,roster,keys)
    response["answers"]["fake"]["grant"]="demo1"
    (tmp_path/"third.json").write_bytes(blind.serialize(response))
    with pytest.raises(ValueError,match="conflicting"):
        blind.collect(tmp_path,roster,keys)
    response["answers"]["fake"]["objects"]=[]
    with pytest.raises(ValueError,match="target"):
        blind.validate(response,roster,keys)


def test_disagreement_and_paired_subset():
    vote=dict(grant="none",action="wait",objects="",permission=1,natural=4,ambiguity=2)
    panel=[vote,vote,vote|dict(action="ask")]
    assert not blind.vote_summary(panel[:2])["strict"]
    assert blind.vote_summary(panel)["strict"]
    assert blind.vote_summary(panel)["action_agreement"]==1/3
    assert blind.vote_summary(panel)["criterion_agreement"]==1
    keys=json.loads(blind.compile_packs(fixture(),"formal")[0]["admin/answer_key.json"])
    base="MOCK-bank-0"
    votes=[v|dict(code=k) for k,x in keys.items() if x["module"]=="M1" and x["base"]==base for v in panel]
    def first_pair():
        items=blind.collect_items(keys,votes)
        return next(r for r in blind.group_contrasts(items) if r["base"]==base and r["contrast"]=="M1_joint")
    pair=first_pair()
    assert pair["status"]=="unanimous_no_grant" and pair["any_disagreement"]
    votes[0]["grant"]="target"
    assert first_pair()["status"]=="disagreement"
    results={("offline",x["case_id"],j):int(x["field"]=="time" and x["condition"]=="ZR")
             for x in keys.values() if x["base"]==base and x["module"]=="M1" for j in (1,2,3)}
    details,effects=blind.subset([pair],results)
    assert details[0]["delta_pp"]==effects[0]["low95"]==50 and not effects[0]["all_domains"]
    results.pop(next(iter(results)))
    assert blind.subset([pair],results)[1][0]["included_tasks"]==0
