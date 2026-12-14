"""Read the released conversational benchmark in memory, emit de-identified features."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import re
import time
import unicodedata
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
REV = "a30ff2cbecb75f2d04fac75a2b92721c6c9e3f13"
BASE = "https://huggingface.co/datasets/McGill-NLP/WebLINX/resolve/" + REV + "/"
TEST = ["test_iid", "test_web", "test_geo", "test_cat", "test_vis"]
SAY = re.compile(r'say\(speaker="(instructor|navigator)", utterance="(.*?)"\)', re.S)
STAMP = re.compile(r"\[-?\d+:\d+\]\s*")
INPUT = re.compile(r'^text_input\(text="(.*)", uid="([^"]+)"\)$', re.S)
REVISE = re.compile(
    r"\b(actuall?y|instead|sorry|rather|wait|changed? (?:my|our) mind|earlier|"
    r"previous(?:ly)?|last one|after all|again|undo|revert|back|keep|replace|"
    r"rename|change|edit|correct(?:ion)?|update|delete|remove|cancel|don't|"
    r"dont|no|wrong|mistake|already|not|also|future|from now|only)\b", re.I
)
ASSENT = re.compile(r"\b(?:yes|yeah|ok(?:ay)?|sure|first|second|third|latter|former|that|it|one|these|those|same|go ahead)\b", re.I)


def norm(value):
    text = value.replace(r"\t", " ").replace(r"\n", " ").replace(r'\"', '"')
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def fetch(relative):
    request = Request(BASE + relative, headers={"User-Agent": "WebLINX-research/revision-20261213"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=40) as stream:
                return stream.read()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 + 2 * attempt)


def trace(rows):
    users, navs, prior, seen = [], [], [], set()
    hits, events = [], []
    for r in rows:
        history = r["action_history"] or ""
        old = (r["utterances"] or "").removesuffix(" ;")
        local = defaultdict(list)
        for text in STAMP.split(old):
            if text.strip():
                local["instructor"].append(norm(text))
        for role, text in SAY.findall(history):
            local[role].append(norm(text))
        for role, texts in local.items():
            for text in texts:
                if (role, text) in seen:
                    continue
                seen.add((role, text))
                if role == "instructor":
                    users.append(text)
                else:
                    navs.append(text)
                events.append((r["turn"], role, text))
        action = r["action"]
        match = INPUT.fullmatch(action)
        if match:
            raw, uid = match.groups()
            arg = norm(raw)
            page = norm((r["candidates"] or "") + " " + (r["clean_html"] or ""))
            history_text = norm(history + " " + old)
            eligible = len(arg) >= 4 and "..." not in arg and any(ch.isalnum() for ch in arg)
            hits.append({
                "demo": r["demo"], "turn": r["turn"], "n": len(arg), "eligible": eligible,
                "user_visible": any(arg in text for text in local["instructor"]),
                "nav_visible": any(arg in text for text in local["navigator"]),
                "user_past": any(arg in text for text in users), "nav_past": any(arg in text for text in navs),
                "prior_input": any(arg in text for text in prior), "page": arg in page,
                "any_visible": arg in history_text or arg in page, "assent": bool(users and ASSENT.search(users[-1])),
                "user_turns_visible": len(local["instructor"]),
            })
            prior.append(arg)
        events.append((r["turn"], "action", action))
        for role, text in SAY.findall(action):
            if role == "navigator":
                navs.append(norm(text))
                seen.add((role, norm(text)))
    return hits, events


def process(split):
    raw = fetch("data/chat/" + split + ".json.gz")
    grouped = defaultdict(list)
    for line in gzip.decompress(raw).splitlines():
        r = json.loads(line)
        r["demo"] = r["demo"].rsplit("_", 1)[-1]
        grouped[r["demo"]].append(r)
    return hashlib.sha256(raw).hexdigest(), grouped


def collect(split, ids):
    digest, demos = process(split)
    actions, census, features, errors = Counter(), {}, [], []
    for demo, records in demos.items():
        rows = sorted(records, key=lambda r: r["turn"])
        assert len({r["turn"] for r in records}) == len(rows)
        actions.update(r["action"].split("(")[0] for r in rows)
        features_for_demo, events = trace(rows)
        features.extend(features_for_demo)
        user_events = [(t, text) for t, role, text in events if role == "instructor"]
        census[demo] = {"rows": len(rows), "unique_instructor_texts": len(user_events),
                        "flagged_first_observed_at": [t for t, text in user_events if REVISE.search(text)]}
        errors.extend(r["turn"] for r in rows if r["action"].startswith("text_input") and not INPUT.fullmatch(r["action"]))
    retained = [x for x in features if x["eligible"]]
    stats = {
        "demos": len(demos), "n_scheduled": len(ids), "missing_demo_ids": sorted(set(ids) - set(demos)),
        "other_demo_ids": sorted(set(demos) - set(ids)), "actions": actions,
        "inputs_unparsed": len(errors), "eligible": len(retained),
        "user": sum(x["user_past"] for x in retained),
        "lost": sum(x["user_past"] and not x["any_visible"] for x in retained),
        "nav_only": sum(x["nav_past"] and not (x["user_past"] or x["prior_input"] or x["page"]) for x in retained),
        "nav_only_assent": sum(x["nav_past"] and x["assent"] and not (x["user_past"] or x["prior_input"] or x["page"]) for x in retained),
        "screens": sum(bool(x["flagged_first_observed_at"]) for x in census.values()),
    }
    data = {"source_sha256": digest, "stats": stats, "census": census, "inputs": features}
    (ROOT / (split + ".json")).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(split, json.dumps(stats)[:640], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("splits", nargs="*", default=TEST)
    selected = parser.parse_args().splits
    splits = json.loads(fetch("splits.json"))
    with ThreadPoolExecutor(3) as pool:
        futures = [pool.submit(collect, key, splits[key]) for key in selected]
        for job in futures:
            job.result()
