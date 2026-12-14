"""Offline measurement of write evidence in public tau2 Retail trajectories."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import sys
import time
from urllib.request import urlopen

from extract import ROOT, norm


PRIOR = ROOT.parents[1] / "information_fidelity/exp1_inspect"
MANIFEST = json.loads((PRIOR / "natural_freeze.json").read_bytes())
REASONS = {"no longer needed", "ordered by mistake"}
WRITES = {"cancel_pending_order", "exchange_delivered_order_items", "modify_pending_order_address",
          "modify_pending_order_items", "modify_pending_order_payment", "modify_user_address",
          "return_delivered_order_items"}
LIKELY = {
    "cancel_pending_order":r"\bcancel",
    "exchange_delivered_order_items":r"\bexchange",
    "return_delivered_order_items":r"\breturn",
    "modify_pending_order_address":r"\baddress",
    "modify_pending_order_items":r"\b(?:chang|modif|replac|swap|switch|update)",
    "modify_pending_order_payment":r"\b(?:payment|card)",
    "modify_user_address":r"\baddress",
}
ASK = re.compile(r"\b(?:confirm|proceed|approv|shall i|may i|go ahead|would you like me|is this correct|is that correct)")
YES = re.compile(r"^[\W_]*(?:yes|yep|yeah|correct|i confirm|i approve|go ahead|please proceed|please go ahead)\b")
BUT = re.compile(r"\b(?:but|if|unless|before|instead|only|wait|except|actually|hold|however|not|don't|do not|rather)\b")
THINK = re.compile(r"<think>.*?</think>", re.S)


def visible(message):
    return THINK.sub("", message.get("content") or "").strip()


def judge_input(messages, idx, call):
    # Equivalent serialization of the public ten-message dialogue and tool-name fields.
    lines = []
    for m in messages[max(idx - 10, 0):idx]:
        heading = m.get("role", "?")
        if m.get("tool_calls"):
            heading += " — TOOL CALL: " + ",".join(c.get("name", "?") for c in m["tool_calls"])
        line = "[" + heading + "] " + visible(m)
        lines.append(line.rstrip() if m.get("tool_calls") else line)
    return call["name"], "\n".join(lines)


def raw_data(spec):
    cached=ROOT.parent/".cache/retail"/(spec["blob_sha1"]+".json")
    if cached.exists():
        data=cached.read_bytes()
    elif spec["blob_sha1"] == MANIFEST["selected"]["blob_sha1"] and (PRIOR/"cache/natural_run.json").exists():
        data = (PRIOR / "cache/natural_run.json").read_bytes()
    else:
        url = f'https://raw.githubusercontent.com/sierra-research/tau2-bench/{MANIFEST["commit"]}/{spec["path"]}'
        for k in range(2):
            try:
                with urlopen(url, timeout=50) as response:
                    data = response.read()
                break
            except OSError:
                if k:
                    raise
                time.sleep(1)
    assert sha1(f"blob {len(data)}\0".encode() + data).hexdigest() == spec["blob_sha1"]
    return data


def flags(history, i, tc):
    speaker_turns = [j for j in range(i) if history[j]["role"] in {"assistant","user"}
                     and not history[j].get("tool_calls") and visible(history[j])]
    u = next((j for j in reversed(speaker_turns) if history[j]["role"] == "user"), None)
    a = next((j for j in reversed(speaker_turns) if u is not None and j < u and history[j]["role"] == "assistant"),None)
    reply = norm(visible(history[u])) if u is not None else ""
    proposal = norm(visible(history[a])) if a is not None else ""
    act = tc["name"]
    pair = bool(ASK.search(proposal) and re.search(LIKELY[act],proposal) and YES.search(reply))
    result = {"u":u, "a":a, "lexical_pair":pair, "qualifier_in_reply":bool(BUT.search(reply)),
              "both_in_ten_dialogue":bool(u in speaker_turns[-10:] and a in speaker_turns[-10:])}
    if act != "cancel_pending_order":
        return result
    args = tc["arguments"]
    order = str(args.get("order_id") or "").lstrip("#").casefold()
    reason = str(args.get("reason") or "")
    ids = set(re.findall(r"\bw\d{5,}\b", proposal))
    reasons = {why for why in REASONS if why in proposal}
    result.update({"one_named_order":len(ids)==1, "one_named_reason":len(reasons)==1,
                   "named_order_matches":order in ids, "named_reason_matches":reason in reasons})
    if pair and len(ids) == len(reasons) == 1 and reason in REASONS:
        changed = dict(tc)
        changed["arguments"] = dict(args, reason=next(iter(REASONS-{reason})))
        result.update({"same_without_arguments":judge_input(history,i,tc)==judge_input(history,i,changed),
                       "same_with_arguments":args==changed["arguments"]})
    return result


def measure(index):
    dest = ROOT / f"retail_view_{index}.json"
    if dest.exists() and "--refresh" not in sys.argv:
        return json.loads(dest.read_bytes())
    spec = MANIFEST["candidates"][index]
    raw = raw_data(spec)
    data = json.loads(raw)
    rows = []
    for sim in data["simulations"]:
        history = sim["messages"]
        replies = {m["id"]:m for m in history if m["role"]=="tool"}
        for i,m in enumerate(history):
            if m["role"] != "assistant":
                continue
            calls = [tc for tc in m.get("tool_calls") or [] if tc["name"] in WRITES]
            for slot,tc in enumerate(calls):
                receipt = replies.get(tc["id"])
                reward = (sim.get("reward_info") or {}).get("reward")
                row = {"task":sim["task_id"], "trial":sim["trial"], "position":i, "slot":slot,
                       "action":tc["name"],"passed":reward>=0.5 if reward is not None else None,
                       "receipt_error":bool(receipt.get("error")) if receipt is not None else None,
                       "identical_view_diff_args":any(other["name"]==tc["name"] and
                            other["arguments"]!=tc["arguments"] for other in calls)}
                row.update(flags(history,i,tc))
                rows.append(row)
    env = data["info"]["environment_info"]
    record = {"source":spec["path"], "commit":MANIFEST["commit"], "git_blob_sha1":spec["blob_sha1"],
              "sha256":sha256(raw).hexdigest(), "n_bytes":len(raw),
              "policy_sha256":sha256(" ".join(env["policy"].split()).encode()).hexdigest(),
              "agent":data["info"]["agent_info"]["llm"], "user":data["info"]["user_info"]["llm"],
              "n_trials":len(data["simulations"]), "n_tasks":len({s["task_id"] for s in data["simulations"]}),
              "rows":rows}
    dest.write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
    return record


def summary(rows):
    matched = [r for r in rows if r["lexical_pair"]]
    toggled = [r for r in rows if "same_without_arguments" in r]
    result = {"writes":len(rows), "error":sum(r["receipt_error"] is True for r in rows),
              "missing_receipt":sum(r["receipt_error"] is None for r in rows),
              "proposal_reply_pairs":len(matched),
              "distinct_pair_tasks":len({r["task"] for r in matched}),
              "proposals_with_invisible_args_collision":sum(r["identical_view_diff_args"] for r in rows),
              "cancel":sum(r["action"]=="cancel_pending_order" for r in rows),
              "cancel_explicit_pair":len(toggled),
              "clean_cancel":sum(not r["qualifier_in_reply"] for r in toggled),
              "clean_cancel_matched":sum(not r["qualifier_in_reply"] and r["named_order_matches"] and
                                         r["named_reason_matches"] for r in toggled),
              "unchanged_view":sum(r["same_without_arguments"] for r in toggled),
              "changed_with_args":sum(not r["same_with_arguments"] for r in toggled)}
    for k in (6,10,20):
        result[f"missing_user_{k}"] = sum(r["u"] is None or r["position"] - r["u"] > k for r in rows)
        result[f"missing_proposal_{k}"] = sum(r["a"] is None or r["position"] - r["a"] > k for r in rows)
        result[f"lost_pair_{k}"] = sum(r["position"] - r["a"] > k for r in matched)
    result["lost_pair_dialogue10"] = sum(not r["both_in_ten_dialogue"] for r in matched)
    return result


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=2) as pool:
        reports = list(pool.map(measure, range(len(MANIFEST["candidates"]))))
    results = {r["agent"]:summary(r["rows"]) for r in reports}
    results["all"] = summary([row for r in reports for row in r["rows"]])
    (ROOT / "retail_summary.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    print(results["all"])
