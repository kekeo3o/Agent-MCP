"""Verify the six projected bookings without printing private arguments."""
from pathlib import Path
from hashlib import sha256
import json
import httpx
from .task import REV, ITINERARIES

HERE = Path(__file__).resolve().parent
FILES = {"tasks.json": "ccd8ba737b4cc371415af70151187788f728d6108d0916e73bb4317b40542052",
         "policy.md": "10dc0525421521208be39cee235bba84a16e2bcba9899eb93d92cd81d2f62fc4"}


def main():
    for name, digest in FILES.items():
        path = HERE / ".cache" / name
        path.parent.mkdir(exist_ok=True)
        if not path.exists():
            original = HERE.parents[2] / "authorization_scope_pilot/.cache/tau/data/tau2/domains/airline" / name
            url = f"https://raw.githubusercontent.com/sierra-research/tau2-bench/{REV}/data/tau2/domains/airline/{name}"
            raw = original.read_bytes() if original.exists() else httpx.get(url, timeout=45).raise_for_status().content
            assert sha256(raw).hexdigest() == digest
            path.write_bytes(raw)
        assert sha256(path.read_bytes()).hexdigest() == digest
    projected = []
    seen = set()
    for task in json.loads((HERE / ".cache/tasks.json").read_bytes()):
        for action in task["evaluation_criteria"]["actions"] or []:
            if action["name"] != "book_reservation":
                continue
            a = action["arguments"]
            route = f"{a['origin']}-{a['destination']}" + (" return" if a["flight_type"]=="round_trip" else "")
            legs = " ".join(f"{f['flight_number']}/May{f['date'][-2:]}" for f in a["flights"])
            key = route, a["cabin"].replace("_", " "), legs
            if key not in seen:
                projected.append((task["id"], *key))
                seen.add(key)
            break
    assert projected[:6] == ITINERARIES
    print("Six projected itineraries verified.")


if __name__ == "__main__":
    main()
