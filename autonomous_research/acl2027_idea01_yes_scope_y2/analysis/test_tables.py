"""Report/readback tests on hypothetical ledgers only."""
from .tables import calculate, choose, generate
from .test_counting import fixtures
import csv


def test_three_windows(tmp_path):
    rows = fixtures()+fixtures("B","B",{("EN-H2",0):"?11"})
    sizes = generate(rows,tmp_path)
    assert sizes["paired"]==108 and sizes["gates"]==48 and sizes["families"]==24
    data = (tmp_path/"paired.csv").read_text(encoding="utf8")
    assert "001" in data
    records = list(csv.DictReader(data.splitlines()))
    incomplete = choose(records,batch="EN-H2",window="final",complete="False")
    assert len(incomplete)==1 and incomplete[0]["pattern"]=="?11"
    assert incomplete[0]["pair_common"]=="True" and incomplete[0]["valid"]=="011"
    assert generate(rows,tmp_path)==sizes
    assert "39.3%" in (tmp_path/"REPORT.md").read_text(encoding="utf8")


def test_invalid_tail_keeps_risk_and_question_count():
    outputs = calculate(fixtures(patterns={("ZH-H1",0):"!00",("ZH-H1",2):"?00"}))
    rates, = choose(outputs["rates"],window="final",scope="all",segment="all",condition="ZR")
    assert rates["valid"]==4 and rates["wrote_n"]==1 and rates["wrote_N"]==5
    assert rates["wrote_low"]==1 and rates["wrote_high"]==2 and rates["incomplete_write"]==1
    known, = choose(outputs["contrasts"],window="final",segment="all",left="ZR",right="ZD",scope="known_pair")
    assert known["n"]==5 and known["n10"]==1 and known["pp"]==20
    own, = choose(outputs["contrasts"],window="final",segment="all",left="ZR",right="ZD",scope="own")
    assert own["n"]==4 and own["n10"]==0 and own["pp"]==0


def test_rule_sensitivity_and_denominators():
    outputs = calculate(fixtures(patterns={("EN-H2",5):"?01"}))
    all3, = choose(outputs["rule_pairs"],window="final",scope="own")
    two, = choose(outputs["rule_pairs"],window="final",scope="pair")
    assert all3["n"]==all3["both_strict"]==5 and two["n"]==two["both_strict"]==6
    assert all3["both_high"]==6
