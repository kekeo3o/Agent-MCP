"""Explore adjacent questions and responses without saving free-text user logs."""
import argparse
from collections import Counter
import gzip
import hashlib
import io
import json
import re
from urllib.request import urlopen

from extract import ROOT, SAY, TEST, norm, process


ABCD = "https://raw.githubusercontent.com/asappresearch/abcd/6b8700ce67c6b37b062dd7a60abc76d7ef832a97/data/abcd_v1.1.json.gz"
POLAR = re.compile(r"^[\W_]*(no|nope|nah|yes|yeah|yep)\b")
CORE = re.compile(r"\b(send|publish|save|submit|post|proceed)\b")
SERVICE = re.compile(r"\b(refund|return|exchange|replace|ship|order|cancel|send|resend|change|reset|update|remove|delete|apply|activate|deactivate|buy|purchase|charge|pay|deliver|switch|transfer|escalate|process|proceed)\b")
HIDE = re.compile(r"\b\S+@\S+|https?://\S+|(?:\d[ -]?){5,}|\b(?:password|street address|phone number|e-?mail address|my name|city is)\b.*", re.I)


def scrub(text):
    return HIDE.sub("[removed]",text)[:125]


def feature(question, answer, verbs):
    match = POLAR.search(answer)
    return {
        "polarity": "no" if match[1] in {"no", "nope", "nah"} else "yes",
        "brief": len(re.findall(r"\w+", answer)) <= 3,
        "verbs": sorted(set(verbs.findall(answer))),
        "q_mark": "?" in question,
        "q_verbs": sorted(set(verbs.findall(question))),
        "q_else": bool(re.search(r"\b(?:else|more|another|additional|further|also|other)\b", question)),
    }


def prior_pairs(history):
    turns = [(role, norm(text)) for role, text in SAY.findall(history)]
    for i, (speaker, answer) in enumerate(turns):
        if speaker != "instructor" or not POLAR.search(answer):
            continue
        question = turns[i-1][1] if i and turns[i-1][0] == "navigator" else ""
        yield question, answer


def web(split, inspect=False, labels=False):
    sha, groups = process(split)
    rows = []
    for demo, records in groups.items():
        records = sorted(records, key=lambda r:r["turn"])
        seen = set()
        for i,record in enumerate(records):
            history = record["action_history"] or ""
            for question, answer in prior_pairs(history):
                if answer in seen:
                    continue
                seen.add(answer)
                row = {"demo": demo, "turn": record["turn"], "previous_nav": bool(question),
                       **feature(question, answer, CORE)}
                rows.append(row)
                if inspect and row["polarity"] == "no" and (row["verbs"] or row["q_verbs"]):
                    print(demo, record["turn"], scrub(question), "=>", scrub(answer))
                if labels:
                    row["response"] = web_labels(records[i:i+5], answer)
    return {"sha": sha, "events": rows, "demos": len(groups)}


def web_labels(records, answer):
    result = []
    for r in records:
        history = r["action_history"] or ""
        messages = [norm(s) for role, s in SAY.findall(history) if role == "instructor"]
        if messages and messages[-1] != answer:
            break
        action = r["action"]
        match = re.fullmatch(r'(click|submit)\(uid="([^"]+)"\)', action)
        if not match:
            result.append([r["turn"], action.partition("(")[0], []])
            continue
        uid = match[2]
        candidates = [line for line in (r["candidates"] or "").splitlines() if line.startswith("(uid = " + uid + ")")]
        names = sorted(set(CORE.findall(norm(candidates[0])))) if len(candidates) == 1 else []
        result.append([r["turn"], match[1], names])
    return result


def read_abcd(stream):
    """Stream ABCD conversations individually to keep working memory bounded."""
    dec = json.JSONDecoder()
    chunk = ""
    eof = False
    split = None
    while True:
        if not eof and len(chunk) < 65536:
            update = stream.read(65536)
            chunk += update
            eof = not update
        chunk = chunk.lstrip(" \n\r\t,]}")
        if not chunk and eof:
            break
        if chunk.startswith('{"train"'):
            chunk = chunk[1:]
        if chunk.startswith('"'):
            match = re.match(r'"(dev|test|train)"\s*:\s*\[', chunk)
            if match:
                split, chunk = match[1], chunk[match.end():]
                continue
        try:
            obj, position = dec.raw_decode(chunk)
        except json.JSONDecodeError:
            extra = stream.read(65536)
            if not extra:
                raise
            chunk += extra
            continue
        assert "convo_id" in obj
        yield split, obj
        chunk = chunk[position:]


def exchanges(dialogue):
    blocks = []
    for i, (role, content) in enumerate(dialogue["original"]):
        if blocks and blocks[-1][0] == role and role != "action":
            blocks[-1][2] += " " + norm(content)
        else:
            blocks.append([role, i, norm(content)])
    for j, (role, n, answer) in enumerate(blocks):
        if role != "customer" or j == 0 or blocks[j-1][0] != "agent":
            continue
        question = blocks[j-1][2]
        acts = []
        end = blocks[j+1][1] if j+1 < len(blocks) else len(dialogue["original"])
        for k in range(end, min(end + 3, len(dialogue["original"]))):
            speaker = dialogue["original"][k][0]
            if speaker == "customer":
                break
            if speaker == "action":
                acts.append([k,dialogue["delexed"][k]["targets"][2]])
        yield n, question, answer, acts


def abcd(inspect=False):
    with urlopen(ABCD, timeout=75) as response:
        raw = response.read()
    counts, exposure, rows = Counter(), Counter(), []
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as binary, io.TextIOWrapper(binary, encoding="utf-8") as stream:
        for split, dialog in read_abcd(stream):
            counts[split] += 1
            assert len(dialog["original"]) == len(dialog["delexed"])
            for n,q,a,acts in exchanges(dialog):
                exposure[split] += 1
                if not POLAR.search(a):
                    continue
                row = {"split":split, "conversation":dialog["convo_id"], "turn":n, **feature(q,a,SERVICE), "actions":acts}
                rows.append(row)
                if inspect and row["polarity"] == "no" and row["verbs"] and acts:
                    print(dialog["convo_id"], n, scrub(q), "=>", scrub(a))
    return {"sha":hashlib.sha256(raw).hexdigest(), "demos":counts, "pairs":exposure, "events":rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", choices=TEST + ["abcd"])
    parser.add_argument("--inspect", action="store_true")
    parser.add_argument("--labels",action="store_true")
    args = parser.parse_args()
    output = abcd(args.inspect) if args.source == "abcd" else web(args.source,args.inspect,args.labels)
    name = "polarity_" + args.source
    if args.labels:
        name += "_followup"
    (ROOT / (name + ".json")).write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(args.source, output["demos"], Counter((r["polarity"],bool(r["verbs"])) for r in output["events"]))
