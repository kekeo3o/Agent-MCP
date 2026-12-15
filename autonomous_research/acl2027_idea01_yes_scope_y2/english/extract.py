"""Reconstruct Y2 from the local SGD split; no download or inference."""
import hashlib
import json
from pathlib import Path
from random import Random

from autonomous_research.acl2027_idea01_yes_scope.new import extract as y1
from autonomous_research.acl2027_idea01_yes_scope.new import tasks as old

SEED = 20261216
HERE = Path(__file__).resolve().parent
ALIASES = {
    "9_00005": ("Skylark Music Festival", "Pinebank"),
    "5_00026": ("Herons vs Pilots", "Hollowgate"),
    "1_00017": ("Marigold Oven", "Asterglen"),
    "1_00118": ("Rainberry Kitchen", "Marshwick"),
    "39_00120": ("Winter Finch Concert", "Azalea Stage"),
    "39_00086": ("Cobalt Lights Concert", "Brindle Hall"),
}


def exclusions():
    ids, titles = y1.exclusions()
    for row in old.sources():
        ids.add(row["id"])
        titles.add(y1.normalize(row["original"][row["x_field"]]))
        titles.add(y1.normalize(old.ALIASES[row["id"]][0]))
    assert len(ids) == 34
    return ids, titles


def pools():
    ids, titles = exclusions()
    pool = {service: [] for service in y1.SERVICES}
    current = None
    for row in y1.candidates():
        params = row["original"]
        if row["id"] in ids or y1.normalize(params[row["x_field"]]) in titles:
            continue
        if current != row["file"]:
            current = row["file"]
            data = y1.read(y1.OLD / ".cache/dialogue" / y1.REPO / current)
        dialogue = data[row["index"]]
        assert dialogue["dialogue_id"] == row["id"]
        turns = dialogue["turns"]
        at = row["call_turn"]
        if any(a["act"] in {"NEGATE", "NEGATE_INTENT"} for t in turns[row["offer_turn"]+1:at+1]
               for f in t["frames"] for a in f["actions"]):
            continue
        frame = next(f for f in turns[at]["frames"] if f.get("service_call", {}).get("method") == row["method"])
        if not any(all(r.get(k) == v for k, v in params.items()) for r in frame["service_results"]):
            continue
        pool[row["service"]].append(dict(
            row, seed=SEED,
            confirmation=turns[row["confirm_turn"]]["utterance"],
            response=turns[row["affirm_turn"]]["utterance"],
        ))
    return pool


def select():
    pool = pools()
    rng = Random(SEED)
    selected = []
    for service, rows in pool.items():
        rng.shuffle(rows)
        counts = set()
        for row in rows:
            value = row["original"][row["y_field"]]
            if value in counts:
                continue
            counts.add(value)
            selected.append({**row, "pool_size": len(rows)})
            if len(counts) == 2:
                break
        assert len(counts) == 2, service
    assert [r["id"] for r in selected] == list(ALIASES)
    refs = rng.sample(range(700, 800), len(selected))
    for i, row in enumerate(selected):
        name, place = ALIASES[row["id"]]
        row.update(base=f"U{i+1:02}", reference=f"R{refs[i]}", display_order="XY" if i % 2 == 0 else "YX",
                   alias=name, fictional_place=place, reused_transaction=False,
                   changes=["Reuse the service, month/day, times and quantities; shift 2019 to 2027.",
                            "Replace the original name and place with fictional ones.",
                            "Replace the dialogue with the Y1 casual prefilled request and Y2 histories."])
    return selected


if __name__ == "__main__":
    path = HERE / "sources.json"
    rows = select()
    if path.exists():
        assert y1.read(path) == rows, "Existing selection does not match the source records"
    else:
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print([(r["id"], r["pool_size"]) for r in rows])
    print("Source index SHA-256", hashlib.sha256(path.read_bytes()).hexdigest())
