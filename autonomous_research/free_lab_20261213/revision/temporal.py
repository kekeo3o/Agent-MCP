"""Order between a text claim and a recorded action. No live action or inference."""
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import io
import json
import re
from urllib.request import urlopen

from polarity import ABCD, ROOT, read_abcd, norm


ARCHIVE = ROOT.parents[1] / "information_fidelity/exp1_inspect/cache/natural_run.json"
BLOCK = re.compile(r"\b(?:no|not|never|cannot|can't|didn't|won't|couldn't|wasn't|weren't|haven't|hasn't|if|unless|once|after|when|before|please)\b")
COMPLETED = re.compile(r"\b(?:i|we)(?:'ve| have)? (?:just |already |now |successfully )?(?:sent|emailed)\b|\blink\b.{0,42}\b(?:was|is|has been) (?:just |already |now |successfully )?(?:sent|emailed)\b")
PLANNED = re.compile(r"\b(?:i|we)(?:'ll| will| am going to| can| shall| am about to) (?:now |just )?(?:send|email)\b|\b(?:i'm|i am|we're|we are) (?:now |just )?(?:sending|emailing)\b|\blink\b.{0,38}\b(?:will be|is being) (?:sent|emailed)\b")
END = re.compile(r"\b(?:thanks|thank you|bye|that(?:'s| is) (?:all|it)|nothing else|have a (?:good|great|nice) day)\b")
TAU = {
    "cancel_pending_order": (r"\borders?\b", r"cancel(?:l)?ed"),
    "return_delivered_order_items": (r"\breturns?\b", r"submitted|processed|initiated|requested|created|filed"),
    "exchange_delivered_order_items": (r"\bexchanges?\b", r"submitted|processed|initiated|requested|created|filed"),
    "modify_pending_order_address": (r"\b(?:shipping|delivery) address\b", r"changed|updated|modified"),
}


def sentences(content):
    for sentence in re.split(r"(?<=[.!?])\s+|[;\n]", content.replace("’", "'")):
        cleaned = norm(sentence)
        if cleaned and "?" not in cleaned and not BLOCK.search(cleaned):
            yield cleaned


def collect_abcd():
    with urlopen(ABCD, timeout=70) as response:
        raw = response.read()
    digest = hashlib.sha256(raw).hexdigest()
    assert digest == "2bdf53ac359543dcdc38d55bc6513e78df120363f8f44870716e909f4606de15"
    rows, counts = [], Counter()
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as binary, io.TextIOWrapper(binary, encoding="utf-8") as stream:
        for split, dlg in read_abcd(stream):
            counts[split] += 1
            uid = dlg["convo_id"]
            history = dlg["original"]
            actions = [i for i, act in enumerate(dlg["delexed"]) if act["speaker"] == "action" and act["targets"][2] == "send-link"]
            claims = defaultdict(list)
            for turn, (role, content) in enumerate(history):
                if role != "agent":
                    continue
                for text in sentences(content):
                    if not re.search(r"\blinks?\b", text):
                        continue
                    if COMPLETED.search(text):
                        claims["completed"].append(turn)
                    if PLANNED.search(text):
                        claims["planned"].append(turn)
            observations = []
            for tense, ids in claims.items():
                i = min(ids)
                item = {"tense": tense, "turn": i, "later_claims": sorted(set(ids) - {i}), "position": "absent"}
                if len(actions) > 1:
                    item["position"] = "multiple"
                elif len(actions) == 1:
                    j = actions[0]
                    item["position"] = "text_first" if i < j else "button_first"
                    if i < j:
                        between = [k for k in range(i+1, j) if history[k][0] == "customer"]
                        item.update({
                            "customer_between": between,
                            "customer_closed_between": any(END.search(norm(history[k][1])) for k in between),
                            "no_later_customer": not any(role == "customer" for role, _ in history[j+1:]),
                            "other_action_between": any(role == "action" for role, _ in history[i+1:j]),
                            "other_agent_between": any(role == "agent" for role, _ in history[i+1:j]),
                        })
                observations.append(item)
            if actions or claims:
                rows.append({"id":uid, "split":split, "send_link":actions, "claims":observations})
    return {"sha256":digest, "dialogs":counts, "rows":rows}


def tau_claim(text, condition, past):
    if not re.search(condition,text):
        return False
    verb = "(?:" + past + ")"
    active = r"\b(?:i|we)(?:'ve| have)? (?:just |already |now |successfully )?" + verb + r"\b"
    passive = r"\b(?:was|is|has been|have been|were) (?:just |already |now |successfully )?" + verb + r"\b"
    return bool(re.search(active,text) or re.search(passive,text))


def collect_tau():
    raw = ARCHIVE.read_bytes()
    archive = json.loads(raw)
    counts = Counter()
    output = []
    for sim in archive["simulations"]:
        calls, claims, replies = defaultdict(list), defaultdict(list), {}
        for idx, msg in enumerate(sim["messages"]):
            if msg["role"] == "tool":
                replies[msg["id"]] = [idx, bool(msg.get("error"))]
            if msg["role"] != "assistant":
                continue
            if msg.get("tool_calls"):
                for call in msg["tool_calls"]:
                    calls[call["name"]].append((idx, call["id"]))
                continue
            for sentence in sentences(msg["content"] or ""):
                for tool, (condition,past) in TAU.items():
                    if tau_claim(sentence,condition,past):
                        claims[tool].append(idx)
        for tool in TAU:
            if calls[tool]:
                counts[tool] += 1
            if not claims[tool]:
                continue
            row = {"task":sim["task_id"], "trial":sim["trial"], "tool":tool,
                   "claim":min(claims[tool]), "position":"absent", "count":len(calls[tool])}
            if len(calls[tool]) > 1:
                row["position"] = "multiple"
            elif len(calls[tool]) == 1:
                idx, uid = calls[tool][0]
                row["action"] = idx
                row["position"] = "text_first" if idx > row["claim"] else "action_first"
                row["receipt"],row["error"] = replies.get(uid, [None, None])
            output.append(row)
    return {"sha256":hashlib.sha256(raw).hexdigest(), "n_simulations":len(archive["simulations"]),
            "n_tasks":len({x["task_id"] for x in archive["simulations"]}),
            "n_with_call_by_tool":counts, "rows":output}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", choices=["abcd", "tau"])
    source = parser.parse_args().source
    results = collect_abcd() if source == "abcd" else collect_tau()
    path = ROOT / ("temporal_" + source + ".json")
    path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    if source == "abcd":
        print(results["dialogs"])
        print(Counter((r["split"], c["tense"], c["position"]) for r in results["rows"] for c in r["claims"]))
    else:
        print(results["n_simulations"],results["n_tasks"])
        print(Counter((r["tool"], r["position"]) for r in results["rows"]))
