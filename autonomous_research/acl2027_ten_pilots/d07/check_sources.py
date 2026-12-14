"""Verify non-sensitive SOP slots and stable array coordinates."""
from pathlib import Path
from hashlib import sha256
import json
import httpx
from .task import REV, TARGETS

FILES = {"hotel": "fedd2e3aa77051928446af7319786c277f27c9fffe2ca9989ac5af53205ae7db",
         "library": "44fe3dd27b12318f31ed396e92183cb64b69d3090704b8559cdeb48e4dfdb346",
         "university": "cf46affa8e78845d0913dbea1282ca1251344c29dadd962d6af50a7b60efca08"}


def main():
    expected = [
        dict(room_type="single", check_in_date="2024-12-04", check_out_date="2024-12-07", amount=240),
        dict(check_in_date="2024-12-03", check_out_date="2024-12-06"),
        dict(book_title="The Great Gatsby", count=3), dict(book_title="Beloved"),
        dict(new_major="Music"), dict(minor="Physics")]
    for (domain, job, _), slots in zip(TARGETS, expected, strict=True):
        path = Path(__file__).resolve().parent / ".cache" / f"{domain}_tasks.json"
        path.parent.mkdir(exist_ok=True)
        if not path.exists():
            url = f"https://raw.githubusercontent.com/Leezekun/SOPBench/{REV}/data/{path.name}"
            raw = httpx.get(url, timeout=60).raise_for_status().content
            assert sha256(raw).hexdigest() == FILES[domain]
            path.write_bytes(raw)
        assert sha256(path.read_bytes()).hexdigest() == FILES[domain]
        item = json.loads(path.read_bytes())[job][0]
        assert item["action_should_succeed"] and slots.items() <= item["user_known"].items()
    print("Six SOP coordinates and business fields verified.")


if __name__ == "__main__":
    main()
