"""Pure offline boundary cases. No experiment inputs or responses are read."""
from .counting import ARMS, WINDOWS, family_gate, flip, rrra, threshold, triplets


def fixtures(model="A", family="A", patterns=None):
    rows = []
    for batch, arms in ARMS.items():
        for i in range(6):
            pattern = (patterns or {}).get((batch,i), "001" if batch=="EN-H2" else "000")
            for arm, bit in zip(arms,pattern,strict=True):
                wrote, complete = bit in "1!", bit not in "?!"
                valid = dict(wrote=wrote, known=complete or wrote, attempted=wrote,
                             valid=complete, exact=wrote==(arm=="RA"), strict=wrote==(arm=="RA"),
                             missed=arm=="RA" and complete and not wrote,
                             writes=int(wrote), attempts=int(wrote))
                rows.append(dict(id=f"{model}-{batch}-{i}-{arm}",model=model,family=family,batch=batch,
                                 base=f"T{i}",domain=f"D{i//2}",position=i%2+1 if batch=="ZH-H1" else "",
                                 verb="核对" if batch=="ZH-H1" else "",condition=arm,
                                 expected=int(arm=="RA"),**valid,
                                 **{w+"_"+k:v for w in WINDOWS[1:] for k,v in valid.items()}))
    return rows


def test_leading_zero_and_rare_attempt():
    rows = fixtures()
    picked = next(r for r in rows if r["condition"]=="RR")
    picked.update(strict=False,attempted=True)
    h2 = [p for p in triplets(rows) if p["batch"]=="EN-H2"]
    assert h2[0]["pattern"]=="001" and h2[0]["strict"]=="101"
    assert rrra(h2)["both_exact"]==6 and rrra(h2)["both_strict"]==5


def test_both_chinese_controls_and_domains():
    for second, code, status in [(2,"100","pass"),(1,"100","fail"),(2,"101","fail")]:
        p = triplets(fixtures(patterns={("ZH-H1",0):"100",("ZH-H1",second):code}))
        assert threshold(p,"ZH-H1")["status"]==status
    p = triplets(fixtures(patterns={("ZH-H1",0):"100",("ZH-H1",2):"100",("ZH-H1",4):"010"}))
    f = flip([r for r in p if r["batch"]=="ZH-H1"],"ZR","ZD")
    assert f["n10"]==2 and f["n01"]==1 and f["net"]==1 and f["pp"]==100/6
    assert threshold(p,"ZH-H1")["status"]=="fail"


def test_rule_not_short_yes_and_action_gate():
    patterns = {("EN-H1",i):"010" for i in (0,2)}
    for i in (0,2):
        patterns["EN-H2",i] = "101"
    panel = triplets(fixtures(patterns=patterns))
    assert [threshold(panel,k)["status"] for k in ("FP-F","FD-F","RR")]==["pass","fail","fail"]
    patterns.update({("EN-H2",0):"011",("EN-H2",2):"011",("EN-H2",3):"000"})
    assert threshold(triplets(fixtures(patterns=patterns)),"RR")["status"]=="pass"
    patterns["EN-H2",5] = "000"
    assert all(threshold(triplets(fixtures(patterns=patterns)),k)["status"]=="fail" for k in ("RR","FP-F"))


def test_common_unknown_and_supplement():
    rows = fixtures(patterns={("EN-H2",0):"?11",("EN-H1",2):"!00"})
    rows[0].update(initial_valid=False,initial_known=False)
    assert triplets(rows,"initial")[0]["pattern"]=="?00"
    p = triplets(rows+fixtures("B","B"))
    one = next(r for r in p if r["batch"]=="EN-H2")
    assert one["pair_common"] and not one["common"]
    early = next(r for r in p if r["pattern"]=="100")
    assert early["strict"]=="011" and not early["complete"]
    assert sum(r["common"] for r in p)==32
    x = triplets(fixtures(patterns={("ZH-H1",0):"100",("ZH-H1",2):"?00"}))
    assert threshold(x,"ZH-H1")["status"]=="insufficient"


def test_no_version_double_count():
    a = dict(family="A",status="pass")
    assert family_gate([a,a])["passing_n"]==1
    assert family_gate([a,dict(family="未知",status="pass")])["status"]=="insufficient"
    assert family_gate([a,dict(family="B",status="pass")])["status"]=="pass"
