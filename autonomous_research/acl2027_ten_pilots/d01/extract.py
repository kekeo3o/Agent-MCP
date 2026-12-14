"""Rebuild only the public source index. No upstream code is executed."""
import hashlib
import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent


def fetch():
    for repo, spec in json.loads((ROOT / "manifest.json").read_text()).items():
        for name, sha in spec["files"].items():
            target = ROOT / ".cache" / repo.split("/")[1] / name
            if not target.exists():
                url = f"https://raw.githubusercontent.com/{repo}/{spec['revision']}/{name}"
                reply = httpx.get(url, timeout=45)
                reply.raise_for_status()
                if hashlib.sha256(reply.content).hexdigest() != sha:
                    raise ValueError(name)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(reply.content)
            if hashlib.sha256(target.read_bytes()).hexdigest() != sha:
                raise ValueError(name)


def store(records):
    path = ROOT / "sources.json"
    if path.exists():
        assert records == json.loads(path.read_text(encoding="utf-8"))
    else:
        path.write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    fetch()
    rows = []
    for f in sorted((ROOT / ".cache/dstc8-schema-guided-dialogue/train").glob("dialogues_*.json")):
        for i, d in enumerate(json.loads(f.read_text(encoding="utf-8"))):
            if len(d["services"]) != 1:
                continue
            turns = d["turns"]
            acts = [{a["act"] for fr in t["frames"] for a in fr["actions"]} for t in turns]
            for j in range(len(turns) - 1):
                if "OFFER_INTENT" not in acts[j] or "AFFIRM_INTENT" not in acts[j+1]:
                    continue
                for t in turns[j+2:]:
                    for frame in t["frames"]:
                        call = frame.get("service_call", {})
                        method = call.get("method")
                        if method not in ("ReserveRestaurant", "BuyEventTickets"):
                            continue
                        if sum(r["call"]["method"] == method for r in rows) >= 3:
                            continue
                        rows.append(dict(file="train/" + f.name, index=i, id=d["dialogue_id"],
                                         offer_turn=j, offer=turns[j]["utterance"],
                                         reply=turns[j+1]["utterance"], call=call))
    assert [r["id"] for r in rows] == ["1_00001", "1_00003", "1_00006", "4_00019", "4_00020", "4_00021"]
    store(rows)
