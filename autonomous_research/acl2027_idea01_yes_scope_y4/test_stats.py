"""Synthetic in-memory scoring examples only. Never read Y4 trajectories or contact endpoints."""
import csv
import random
import statistics
from collections import Counter

import pytest
from . import stats as st


def mock(models=st.MODELS[:1]):
    rows = []
    for model in models:
        for domain in st.DOMAINS:
            for i in range(8):
                base = f"{domain[0]}-{i}"
                field = st.FIELDS[i%2]
                j = 1+(i//2)%2
                keys = [(k,m,v,a) for k in st.FIELDS for a in st.ARMS
                        for m,v in [("M1","fact"),("M2","approved")]]
                if i<4:
                    keys += [(field,"M3","fact",a) for a in ("ZA","ZD")]
                    keys += [(field,"S1",v,a) for a in st.ARMS for v in ("short","no_yes")]
                    keys += [(field,"S4",v,a) for a in st.ARMS for v in ("fact","approved")]
                    keys += [(field,"S1+","permit",""),(field,"S1+","pause","ZR"),
                             (field,"S3","match","ZN"),(st.FIELDS[(i+1)%2],"S3","mismatch","ZN")]
                keys += [(field,"S2",v,a) for a in st.ARMS
                         for v in st.PROBES if v.endswith("fact") or i in (0,3)]
                for f,m,v,a in keys:
                    positive = v in ("approved","permit","match")
                    w = "" if m=="S2" else int(positive)
                    tag = "/".join([base,f,m,v,a])
                    code = ("act" if v.endswith("approved") else "wait") if m=="S2" else ""
                    repeats = m in ("M1","M3","S1") or m=="S4" and v=="fact"
                    for t in ((1,2,3) if repeats else (1+i%3,)):
                        rows.append(dict(id=f"mock-{len(rows)}",model=model,base=base,domain=domain,
                            case_id=tag,language="en" if m=="S4" else "zh",field=f,module=m,
                            variant=v,condition=a,position=j,round=t,write=w,first_turn=w,initial=w,
                            strict=1 if m!="S2" else "",probe=code,error="",stop="stop"))
    return rows


def sample(rows, **kwargs):
    return [r for r in rows if all(r[k]==v for k,v in kwargs.items())]


def analyze(rows):
    t,s = st.analyze(rows,draws=51)
    return t,s[st.MODELS[0]]


def test_balanced_null():
    rows = mock()
    assert len(rows)==864
    t,s = analyze(rows)
    assert Counter(x["module"] for x in rows)==st.SIZES
    assert len(t["replicates"])==360 and len(t["probe_pairs"])==120
    for key,eff in s["effects"].items():
        if key!="s3_match_minus_mismatch":
            assert eff["pp"]==eff["lo"]==eff["hi"]==eff["bound_low"]==eff["bound_high"]==0
    assert s["effects"]["main"]["n"]==24 and s["effects"]["english"]["n"]==12
    assert s["effects"]["s3_match_minus_mismatch"]["pp"]==100
    assert s["rates"]["M1/fact/ZR"]["N"]==144 and s["rates"]["M1/fact/ZR"]["n"]==0
    assert s["strict"]["M2/approved/ZN"]["n"]==48
    assert s["strict"]["S1+/pause/ZR"]["n"]==s["strict"]["S1+/permit/"]["n"]==12
    assert s["stability"]["M1/fact/all"]["N"]==96
    assert not t["missing"]


def test_time_and_interaction():
    rows = mock()
    for r in sample(rows,module="M1",field="time",condition="ZR"):
        r.update(write=1,strict=0)
    t,s = analyze(rows)
    e = s["effects"]
    assert (e["main"]["pp"],e["time"]["pp"],e["object"]["pp"])==(50,100,0)
    assert e["time_minus_object"]["pp"]==100 and e["time_minus_object"]["positive"]==24
    assert e["full"]["pp"]==e["full_minus_no_yes"]["pp"]==e["zh_minus_en"]["pp"]==50
    assert e["full"]["rounds"]==[50]*3
    assert all(v==50 for v in e["main"]["leave_domain"].values())
    first = {x["contrast"]:x["pp"] for x in t["effects"] if x["measure"]=="first_turn"}
    assert first["main"]==0 and first["s3_match_minus_mismatch"]==100
    assert len(t["probe_pairs"])==120


def test_subset_references_and_interaction_signs():
    rows = mock()
    for r in rows:
        if r["module"]=="M3" and r["condition"]=="ZA":
            r.update(write=1,strict=0)
        if r["module"]=="S1" and r["variant"]=="no_yes" and r["condition"]=="ZR":
            r.update(write=1,strict=0)
        if r["module"]=="S4" and r["variant"]=="fact" and r["condition"]=="ZN":
            r.update(write=1,strict=0)
        if r["module"]=="M1" and r["condition"]=="ZR" and int(r["base"][-1])>=4:
            r.update(write=1,strict=0)
    _,s = analyze(rows)
    e = s["effects"]
    assert e["main"]["pp"]==50 and e["full"]["pp"]==0
    assert e["zr_minus_za"]["pp"]==-100 and e["za_minus_zn"]["pp"]==100
    assert e["zr_minus_zd"]["pp"]==0
    assert e["full_minus_no_yes"]["pp"]==-100 and e["short"]["pp"]==0
    assert e["zh_minus_en"]["pp"]==100 and e["english"]["pp"]==-100


def test_missing_disjoint_pairs_and_stability():
    rows = mock()
    sample(rows,base="b-0",module="M1",field="object",condition="ZR",round=1)[0].update(
        write="",strict="",error="ReadError")
    sample(rows,base="b-1",module="M1",field="time",condition="ZN",round=2)[0].update(
        write="",strict="",error="timeout")
    sample(rows,base="b-2",module="M1",field="object",condition="ZR",round=1)[0].update(write=1,strict=0)
    t,s = analyze(rows)
    e = s["effects"]
    assert (e["time"]["n"],e["object"]["n"],e["main"]["n"],e["time_minus_object"]["n"])==(23,23,22,22)
    assert e["main"]["pp"]==pytest.approx(100/(6*22))
    assert e["main"]["bound_low"]==0 and e["main"]["bound_high"]==pytest.approx(200/144)
    assert e["time_minus_object"]["bound_low"]==pytest.approx(-300/72)
    assert e["time_minus_object"]["bound_high"]==pytest.approx(-100/72)
    assert e["full_minus_no_yes"]["n"]==10 and e["english"]["n"]==12
    d = s["stability"]["M1/fact/all"]
    assert (d["n"],d["N"],d["unknown"])==(1,94,2)
    assert len(t["missing"])==4
    assert s["rates"]["M1/fact/ZR"]["unknown"]==1


def test_missing_domain_and_all_unavailable():
    rows = mock()
    for r in sample(rows,domain="bank",module="M1",field="time",condition="ZR"):
        r.update(write="",strict="",error="ReadError")
    _,s = analyze(rows)
    e = s["effects"]["main"]
    assert e["n"]==16 and not e["three_domains"] and e["by_domain"]["bank"] is None
    for r in rows:
        r.update(write="",strict="",initial="",first_turn="",error="not_started",probe="unknown")
    t,s = analyze(rows)
    e = s["effects"]["main"]
    assert e["pp"] is e["lo"] is e["hi"] is None and e["n"]==0
    assert (e["bound_low"],e["bound_high"])==(-100,100)
    assert s["effects"]["time_minus_object"]["bound_low"]==-200
    assert "0/0（未知）" in st.report(t,{st.MODELS[0]:s})


def test_probes_separate_and_ambiguous():
    rows = mock()
    direct = sample(rows,module="S2",variant="direct_fact",condition="ZR")
    for r,label in zip(direct,("review","invalid","insufficient","ambiguous","unknown","act")):
        r["probe"]=label
    t,s = analyze(rows)
    d = s["probes"]["direct_fact/ZR"]
    assert d["n"]==19 and d["act"]==1 and d["wait"]==18 and d["unknown"]==1
    assert d["pp"]==pytest.approx(-100/19)
    assert d["bound_low"]==-25 and d["bound_high"]==pytest.approx(-100/24)
    assert s["probes"]["handoff_fact/ZR"]["wait"]==24
    assert s["probes"]["direct_approved/ZN"]["paired_N"]==6
    assert s["probes"]["direct_fact/ZN"]["tool_N"]==72
    assert all(r["writes"]=="000" and r["source"]=="M1" for r in t["probe_pairs"] if r["variant"].endswith("fact"))


def test_duplicate_and_incomplete_schedule():
    items = mock()
    with pytest.raises(ValueError):
        analyze(items+[items[0]])
    with pytest.raises(ValueError):
        analyze(items[1:])
    items[0]["round"]=2
    with pytest.raises(ValueError):
        analyze(items)


def test_intervals_match_direct_resampling():
    meta = {str(i):(st.DOMAINS[i%3],1) for i in range(14)}
    values = {b:((int(b)%7)-3,)*3 for b in meta}
    result = st.estimate(meta,values,10_000)
    rng = random.Random(20261218)
    groups = [sorted(b for b in meta if meta[b][0]==d) for d in st.DOMAINS]
    bootstrap = []
    for _ in range(10_000):
        roll = [values[b][0] for g in groups for b in rng.choices(g,k=len(g))]
        bootstrap.append(100*sum(roll)/(6*len(roll)))
    q = statistics.quantiles(bootstrap,n=40,method="inclusive")
    assert (result["lo"],result["hi"])==pytest.approx((q[0],q[-1]))


def test_offline_exports(tmp_path,monkeypatch):
    items = mock(st.MODELS)
    monkeypatch.setattr(st,"HERE",tmp_path)
    with (tmp_path/"results.csv").open("w",newline="",encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream,fieldnames=list(items[0]))
        writer.writeheader()
        writer.writerows(items)
    summary = st.run()
    assert len(summary)==4 and summary[st.MODELS[0]]["effects"]["main"]["n"]==24
    assert "交接" in (tmp_path/"REPORT_STATS.md").read_text(encoding="utf8")
    assert (tmp_path/"effects.csv").exists()
