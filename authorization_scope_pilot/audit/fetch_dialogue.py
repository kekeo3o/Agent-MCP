"""Fetch pinned Google dialogue data, retaining only SGD and TM-1 files locally."""

import hashlib
import json
import re
import tarfile
from collections import Counter
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".cache" / "dialogue"
MANIFEST = ROOT / "audit" / "dialogue_files.json"
REVISIONS = {
    "dstc8-schema-guided-dialogue": "e852981ae34990f4358979625854259302feaa78",
    "Taskmaster": "d92cb6af3005f1dc09c39e75e7daf4a04905e00b",
}


def extract(repo, rev):
    url = f"https://codeload.github.com/google-research-datasets/{repo}/tar.gz/{rev}"
    archive = CACHE / f"{repo}.tar.gz"
    if not archive.exists():
        with httpx.stream("GET", url, timeout=120) as response:
            response.raise_for_status()
            with archive.with_suffix(".part").open("wb") as out:
                for chunk in response.iter_bytes():
                    out.write(chunk)
        archive.with_suffix(".part").rename(archive)
    files = {}
    with tarfile.open(archive, mode="r|gz") as tar:
        for member in tar:
            name = member.name.removeprefix(f"{repo}-{rev}/")
            if not member.isfile() or not re.fullmatch(
                r"(train|dev|test)/(dialogues_[0-9]+|schema)\.json|LICENSE\.txt|README\.md"
                r"|TM-1-2019/(instructions/|train-dev-test/)?[a-zA-Z0-9._ -]+\.(json|txt|md|csv)",
                name,
            ):
                continue
            data = tar.extractfile(member).read()
            target = CACHE / repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists() and target.read_bytes() != data:
                raise ValueError(f"Local file differs from archive: {name}")
            if not target.exists():
                target.write_bytes(data)
            files[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    if not files:
        raise ValueError("Archive prefix did not match source revision")
    return dict(revision=rev, url=url, files=files)


def summarize():
    """Report dialogue-level counts separately from the number of service calls."""
    sgd = CACHE / "dstc8-schema-guided-dialogue"
    for split in ("train", "dev", "test"):
        counts = Counter()
        paths = sorted((sgd / split).glob("dialogues_*.json"))
        counts["files"] = len(paths)
        for path in paths:
            for row in json.loads(path.read_text(encoding="utf-8")):
                counts["dialogues"] += 1
                if "Calendar_1" not in row["services"]:
                    continue
                counts["with_calendar"] += 1
                single = row["services"] == ["Calendar_1"]
                counts["calendar_only"] += single
                adds = 0
                for index, turn in enumerate(row["turns"]):
                    for frame in turn["frames"]:
                        call = frame.get("service_call", {})
                        if frame["service"] != "Calendar_1" or call.get("method") != "AddEvent":
                            continue
                        adds += 1
                        counts["AddEvent_calls"] += 1
                        counts["with_results"] += bool(frame.get("service_results"))
                        if index >= 2 and all(
                            any(a["act"] == act for f in row["turns"][index - offset]["frames"]
                                if f["service"] == "Calendar_1" for a in f["actions"])
                            for offset, act in [(2, "CONFIRM"), (1, "AFFIRM")]
                        ):
                            counts["CONFIRM_AFFIRM_before_AddEvent"] += 1
                counts["dialogues_with_AddEvent"] += bool(adds)
                counts["calendar_only_with_AddEvent"] += single and bool(adds)
        print(split, dict(counts))
    tm = CACHE / "Taskmaster" / "TM-1-2019"
    for name in ("self-dialogs.json", "woz-dialogs.json"):
        rows = json.loads((tm / name).read_text(encoding="utf-8"))
        auto = [r for r in rows if r["instruction_id"].startswith("auto-repair-")]
        print(name, len(rows), len(auto), "auto-repair dialogues")


if __name__ == "__main__":
    CACHE.mkdir(parents=True, exist_ok=True)
    result = {repo: extract(repo, rev) for repo, rev in REVISIONS.items()}
    if MANIFEST.exists():
        if json.loads(MANIFEST.read_text(encoding="utf-8")) != result:
            raise ValueError("The files did not match the pinned manifest")
    else:
        MANIFEST.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print({repo: len(item["files"]) for repo, item in result.items()})
    summarize()
