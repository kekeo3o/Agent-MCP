"""Rebuild the offline source index from the previously audited SGD training split."""

import hashlib
import json
import random
import re
import unicodedata
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OLD = ROOT / "authorization_scope_pilot"
TEN = ROOT / "autonomous_research" / "acl2027_ten_pilots"
REPO = "dstc8-schema-guided-dialogue"
REVISION = "e852981ae34990f4358979625854259302feaa78"
SEED = 20261215
SERVICES = {
    "Events_2": ("tickets", "BuyEventTickets", "event_name", "number_of_tickets"),
    "Restaurants_1": ("restaurant", "ReserveRestaurant", "restaurant_name", "party_size"),
    "Calendar_1": ("calendar", "AddEvent", "event_name", "event_time"),
}


def read(path):
    return json.loads(path.read_bytes())


def normalize(value):
    return re.sub("[^a-z0-9]+", "", unicodedata.normalize("NFKD", value).casefold())


def exclusions():
    old = read(TEN / "d01/sources.json")
    prior = {r["id"]: r["call"]["parameters"] for r in old}
    for path in [OLD / "data/sources.json", OLD / "replication/calendar.json"]:
        prior.update({r["source_id"]: r["original"]["service_call"]["parameters"]
                      for r in read(path) if r["domain"] == "calendar"})
    assert len(prior) == 22
    titles = {normalize(r.get("event_name", r.get("restaurant_name"))) for r in prior.values()}
    return set(prior), titles


def candidates():
    spec = read(OLD / "audit/dialogue_files.json")[REPO]
    assert spec["revision"] == REVISION

    def checked(path):
        raw = (OLD / ".cache" / "dialogue" / REPO / path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != spec["files"][path]["sha256"]:
            raise ValueError(f"Cache mismatch for {path}")
        return json.loads(raw)

    fields = {}
    for svc in checked("train/schema.json"):
        service = svc["service_name"]
        if service in SERVICES:
            intent = next(it for it in svc["intents"] if it["name"] == SERVICES[service][1])
            assert intent["is_transactional"]
            fields[service] = set(intent["required_slots"]) | set(intent["optional_slots"])
    old_ids, seen = exclusions()
    paths = sorted(k for k in spec["files"] if k.startswith("train/dialogues_"))
    assert len(paths) == 127
    for path in paths:
        for index, row in enumerate(checked(path)):
            if len(row["services"]) != 1 or row["dialogue_id"] in old_ids:
                continue
            service = row["services"][0]
            if service not in SERVICES:
                continue
            domain, method, x, y = SERVICES[service]
            turns = row["turns"]
            calls = [(i, f) for i, t in enumerate(turns) for f in t["frames"]
                     if f.get("service_call", {}).get("method") == method]
            if len(calls) != 1:
                continue
            at, frame = calls[0]
            if at < 2 or not frame.get("service_results"):
                continue
            acts = [{a["act"] for f in t["frames"] for a in f["actions"]} for t in turns]
            if not ("CONFIRM" in acts[at-2] and "AFFIRM" in acts[at-1] and "NOTIFY_SUCCESS" in acts[at]):
                continue
            offers = [j for j in range(at-2) if "OFFER_INTENT" in acts[j] and "AFFIRM_INTENT" in acts[j+1]]
            if not offers or sum("CONFIRM" in group for group in acts[:at]) != 1:
                continue
            params = frame["service_call"]["parameters"]
            if set(params) != fields[service] or any(not v or "dontcare" in str(v) for v in params.values()):
                continue
            title = normalize(params[x])
            if title in seen:
                continue
            seen.add(title)
            if service == "Calendar_1" and re.search("appointment|viewing|reservation|baseball", params[x], re.I):
                continue
            yield {
                "dataset": "Google SGD", "revision": REVISION, "license": "CC BY-SA 4.0",
                "file": path, "file_sha256": spec["files"][path]["sha256"], "index": index,
                "url": f"https://github.com/google-research-datasets/{REPO}/blob/{REVISION}/{path}",
                "id": row["dialogue_id"], "service": service, "domain": domain,
                "offer_turn": offers[0], "confirm_turn": at-2, "affirm_turn": at-1, "call_turn": at,
                "method": method, "original": params, "x_field": x, "y_field": y,
                "seed": SEED, "kind": "public_adaptation",
            }


def select():
    pool = {service: [] for service in SERVICES}
    for row in candidates():
        pool[row["service"]].append(row)
    rng = random.Random(SEED)
    selected = []
    for service, rows in pool.items():
        rng.shuffle(rows)
        taken = set()
        for row in rows:
            value = row["original"][row["y_field"]]
            if value in taken:
                continue
            taken.add(value)
            selected.append(row)
            if len(taken) == 4:
                break
        assert len(taken) == 4, service
        print(service, len(rows), "candidates, selected", len(taken))
    return selected


if __name__ == "__main__":
    output = HERE / "sources.json"
    rows = select()
    if output.exists():
        assert read(output) == rows, "Existing source index does not match deterministic extraction"
    else:
        output.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n",
                          encoding="utf-8", newline="\n")
