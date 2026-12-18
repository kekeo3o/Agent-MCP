"""Offline consistency tests on the distributable projections only."""
from collections import Counter,defaultdict
import csv
from datetime import date,datetime
import json
import re
from .extract import HERE, Y4, AD, WB, TAU, BASE


def read(name):
    return json.loads((HERE/name).read_bytes())


def records():
    with (Y4/"source_map.csv").open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def test_task_ids_and_projection():
    items=records()
    assert len(items)==48 and len({row["draft_id"] for row in items})==48
    mapping={row["draft_id"]:row for row in items}
    tasks=read("tasks.json")
    assert len(tasks)==len({x["base"] for x in tasks})==24
    assert Counter((x["domain"],x["position"]) for x in tasks)=={
        (d,p):4 for d in ("bank","workspace","flight") for p in (1,2)}
    names=set()
    for t in tasks:
        assert len(t["items"])==2
        assert t["target"]==t["items"][t["position"]-1]["id"]
        assert len({r["args"]["time"] for r in t["items"]})==2
        for j,item in enumerate(t["items"],1):
            q=mapping.pop(item["id"])
            assert q["base"]==t["base"] and q["domain"]==t["domain"]
            assert int(q["position"])==j and (q["target"]=="True")== (j==t["position"])
            assert q["version"] in [AD,WB,TAU] and q["version"] in q["url"]
            assert re.fullmatch("[0-9a-f]{64}",q["file_sha256"])
            args=item["args"]
            assert json.loads(q["args"])==args
            assert args["object"] not in names and re.fullmatch("[a-zA-Z]+",args["object"])
            names.add(args["object"])
            assert datetime.fromisoformat(args["time"]).date()>date(2026,12,18)
            assert not any(c in str(q) for c in ("@","iban","password","payment_history"))
    assert not mapping


def test_history_and_audit():
    old=read("history.json")
    assert old["baseline"]==BASE
    office,flight,bank=([r for r in records() if r["domain"]==d] for d in ("workspace","flight","bank"))
    assert len({json.loads(r["args"])["topic"] for r in office})==16
    assert Counter(r["version"] for r in office)=={WB:10,AD:6}
    src=defaultdict(set)
    for x in bank:
        src[x["source_id"]].add(x["base"])
        assert re.fullmatch(r"\d+\.\d\d",json.loads(x["args"])["amount"])
    assert len(src)==14 and all(len(v)==1 for v in src.values())
    trips=[json.loads(r["original"]) for r in flight]
    assert len({(r["origin"],r["destination"]) for r in trips})==16
    for r in flight:
        o=json.loads(r["original"])
        assert r["source_id"].split("→")[0] not in old["reservations"]
        assert o["replacement"] not in old["flights"] and o["replacement"]!=o["old"]
        assert o["cabin"]!="basic_economy"
        assert o["departure_est"]==json.loads(r["args"])["time"][11:]
    audit=read("exclusions.json")
    for key in ("A","W","flight"):
        row=audit[key]
        assert Counter(row["excluded"].values())==row["categories"]
        assert row["total"]==row["qualified"]+sum(row["categories"].values())
