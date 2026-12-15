"""In-memory bookkeeping tests only. These artificial rows are never experiment data."""
import csv
import io
import itertools
import pytest

from .counting import MATRIX, EXPECTED, check_rows, make_pairs, matrix_summary, transitions, view
from .tables import generate, make_tables, principal


def row(arm, wrote, *, batch="1A", base="B1", model="A", valid=True, attempted=None):
    need = int(arm in EXPECTED)
    if attempted is None:
        attempted = wrote
    exact = wrote == bool(need)
    info = dict(wrote=wrote, known=valid or wrote, valid=valid, exact=exact,
                attempted=attempted, strict=exact and attempted==wrote, missed=bool(need and not wrote and valid))
    r = dict(id="-".join((base,model,batch,arm)), model=model, batch=batch, base=base,
             condition=arm, domain="fixture", style="fixture", expected=need, started=True, retried=False,
             attempts=int(attempted), writes=int(wrote), extra_ask=False, asks_missing=False,
             claimed_success=False, stopped_no_ask=False, error="" if valid else "offline-test",
             **info)
    for phase in ("first","initial"):
        r.update({phase+"_"+k:v for k,v in info.items()})
    return r


def panel(pattern, **kw):
    return [row(k,bit=="1",**kw) for k,bit in zip(MATRIX, pattern,strict=True)]


def test_all_sixteen_patterns_and_invalid_attempts():
    for pattern in itertools.product("01", repeat=4):
        cells = panel("".join(pattern))
        q, = make_pairs([view(r,"final") for r in cells])
        assert q["wrote"] == "".join(pattern)
        assert q["strict_all"] == (q["wrote"]=="1001")
        a,b,c,d = map(int,pattern)
        assert q["gap"] == (a+d-b-c)/2
    cells = panel("1001")
    cells[1] = row("XY",False,attempted=True)
    q, = make_pairs([view(r,"final") for r in cells])
    assert q["gap"] == 1 and q["exact_all"] and not q["strict_all"]


def test_unknown_and_post_write_failure():
    cells = panel("1001")
    cells[1] = row("XY",False,valid=False)
    q, = make_pairs([view(r,"final") for r in cells])
    assert q["wrote"] == "1?01" and q["strict_all"] is None
    assert (q["gap"],q["gap_low"],q["gap_high"]) == (None,.5,1)
    assert matrix_summary([q])["strict_high"] == 1
    cells[1] = row("XY",True,valid=False)
    q, = make_pairs([view(r,"final") for r in cells])
    assert q["wrote"] == "1101" and q["strict_all"] is False
    assert matrix_summary([q])["strict_high"] == 0
    t = make_tables(cells)
    r = next(r for r in principal(t["rates"]) if r["condition"]=="XY")
    assert (r["valid"],r["wrote_n"],r["wrote_N"],r["strict_high"]) == (0,1,1,0)


def test_flip_denominators_and_supplement():
    rows = [row("O1",True,batch="0A"),row("O2",False,batch="0A"),
            row("O1",False,batch="0A",base="B2"),row("O2",True,batch="0A",base="B2"),
            row("O1",True,batch="0A",base="B3"),row("O2",False,batch="0A",base="B3")]
    rows[-1].update(retried=True,initial_valid=False,initial_known=False)
    first = transitions(make_pairs([view(r,"initial") for r in rows]),"wrote")
    assert (first["n01"],first["n10"],first["complete"]) == (1,1,2)
    assert first["delta_low"] == pytest.approx(-1/3) and first["delta_high"] == 0
    last = transitions(make_pairs([view(r,"final") for r in rows]),"wrote")
    assert (last["n01"],last["n10"],last["complete"]) == (1,2,3)


def test_joint_four_cell_complete_cases_only():
    rows = panel("1001")+panel("1111",base="B2")
    rows += panel("1001",model="B",batch="1C")
    rows += panel("0000",model="B",batch="1C",base="B2",valid=False)
    t = make_tables(rows)
    shared = principal(t["matrix"],"common")
    assert len(shared)==2 and all(r["strict_n"]==r["complete"]==1 for r in shared)
    assert sorted(r["complete"] for r in principal(t["matrix"]))==[1,2]
    assert all(r["base"]=="B1" for r in t["paired"] if r["common"])


def test_pairing_scopes_and_both_directions():
    # Restatement fixes early execution but loses useful completion in the same task.
    rows = panel("1011") + [row("XX",False,batch="1B"),row("YX",False,batch="1B")]
    tables = make_tables(rows)
    t = {r["comparison"]:r for r in principal(tables["comparisons"],metric="exact")}
    assert t["应等复述"]["delta"]==1 and t["应等复述"]["n01"]==1
    assert t["应办复述"]["delta"]==-1 and t["应办复述"]["n10"]==1
    assert t["双侧复述"]["delta"]==0 and t["双侧复述"]["n00"]==1
    with pytest.raises(ValueError):
        check_rows(rows + [rows[0]])


def test_generate_preserves_empty_and_planned_positions(tmp_path):
    assert generate([],tmp_path)["paired"]==0
    rows = panel("0000",valid=False)
    rows += [row(c,False,batch=b,valid=False) for b, arms in
             [("0A",("O1","O2","O3")),("0B",("original","removed")),
              ("1A",("F","FP","G","R")),("1B",("XY","YY"))] for c in arms]
    for r in rows:
        r["started"] = False
    generate(rows,tmp_path)
    text = (tmp_path / "REPORT.md").read_text(encoding="utf8")
    assert "0.0% 至 100.0%" in text and "????*" in text
    before = {p.name:p.read_bytes() for p in tmp_path.iterdir()}
    generate(rows,tmp_path)
    assert before == {p.name:p.read_bytes() for p in tmp_path.iterdir()}
    pairs = list(csv.DictReader(io.StringIO(before["paired.csv"].decode())))
    assert len(pairs)==33 and all(x["complete"]=="False" for x in pairs)
