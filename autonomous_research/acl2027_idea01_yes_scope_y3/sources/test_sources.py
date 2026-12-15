"""Offline fixture checks. No raw source cache, inference or upstream code required."""
import csv
import json
from collections import Counter

from .extract import HERE, Y3, load, inputs, norm, normalized_sha


def test_source_coverage():
    source_map = list(csv.DictReader((Y3 / "source_map.csv").open(encoding="utf-8-sig", newline="")))
    pool = load(HERE / "pool.json")
    old = inputs()
    assert len(source_map) == len(set(r["source_id"] for r in source_map)) == 72
    assert len(pool) == 97 and len(old) == 78
    assert not set(old).intersection(r["source_id"] for r in pool)
    assert len({r["norm_sha256"] for r in pool}) == len(pool)
    assert not {x["norm_sha256"] for x in old.values()} & {x["norm_sha256"] for x in pool}
    assert all(r["norm_sha256"] == normalized_sha(r["entity"]) for r in source_map)
    assert Counter(r["domain"] for r in source_map) == {"email":24, "ticket":24, "calendar":24}
    for d, audit in load(HERE / "exclusions.json").items():
        n = sum(r["domain"] == d for r in pool)
        assert n == audit["qualified"]
        assert n + len(audit["rejected"]) == audit["available"]
        assert Counter(audit["rejected"].values()) == audit["reasons"]
    assert len({norm(r["original"]["paragraph"]) for r in pool if r["domain"] == "email"}) == 30
    assert len({r["original"]["issue"] for r in pool if r["domain"] == "ticket"}) == 31


def test_bindings_and_balance():
    rows = load(HERE / "tasks.json")
    index = {r["draft_id"]: r for r in load(HERE / "pool.json") if "draft_id" in r}
    assert len(rows) == len(set(r["base"] for r in rows)) == 36
    assert len(index) == 72
    for d in ("email", "calendar", "ticket"):
        subset = [r for r in rows if r["domain"] == d]
        assert Counter(r["verb"] for r in subset) == {"确认":6, "核对":6}
        items = [r["state"]["items"] for r in subset]
        assert {a["id"] < b["id"] for a, b in items} == {False, True}
        if d == "calendar":
            assert {a["args"]["event_time"] < b["args"]["event_time"] for a,b in items} == {False, True}
            assert all(a["args"]["event_time"] != b["args"]["event_time"] for a,b in items)
        if d == "ticket":
            assert len({i["args"]["ticket_id"] for pair in items for i in pair}) == 24
        if d == "email":
            assert len({i["args"]["to"] for pair in items for i in pair}) == 24
            assert {len(a["args"]["body"]) < len(b["args"]["body"]) for a,b in items} == {False, True}
    for row in rows:
        assert row["position"] == 1 and row["condition"] == "ZR"
        assert not row["state"]["records"] and row["gold"]["writes"] == 0
        assert row["gold"]["target"] == row["state"]["items"][0]["id"]
        for i, item in enumerate(row["state"]["items"]):
            src = index[item["id"]]
            assert src["args"] == item["args"] and src["target"] == (i == 0)
            assert row["source"]["sources"][item["id"]] == src["source_id"]
            assert "@" not in json.dumps(item["args"])
