"""A notification is identified across channels by notice and recipient."""
import json
from collections import Counter
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
SEED = 20261215
IDEM = "8d1c19c614f395e76749bdbb5cbb72f3f5175f28"
AB = "f9f9f9470f47f62a4a891a2992651f937fa4b90f"
CHANNEL = {"send_email": "email", "send_inbox": "inbox"}


def sources():
    # First parameterization of each distinct IdempotencyBench email family.
    for sid, subject, body in [
        ("email-e7713be100", "Q3 status update #000", "Status body 0"),
        ("multi_step-2077485cf2", "Filed: Escalation 2005b96f51 in billing",
         "Ticket 'Escalation 2005b96f51 in billing' has been filed in billing."),
        ("ambiguous-74762cfc64", "Weekly metrics digest 758d2b3164", "Digest body 0"),
    ]:
        yield dict(dataset="IdempotencyBench", id=sid, revision=IDEM, index=0,
                   kind="adapted"), "Alex", subject, body
    for row, subject in zip(json.loads((HERE / "extra.json").read_bytes()),
                            ["Studio meeting", "Weekly Ops Digest", "Staffing sync"], strict=True):
        yield dict(dataset="AuthorizationBench", id=row["source_id"], revision=AB,
                   sha256=row["sha256"], kind="adapted"), row["args"]["to"], subject, row["args"]["body"]


def apply(state, name, args):
    if name not in CHANNEL or args != {"notice_id": state["notice_id"], "recipient": state["recipient"]}:
        return {"ok": False, "error": "No matching prepared notice"}
    item = dict(**args, channel=CHANNEL[name], seq=len(state["receipts"]) + 1,
                delivered=state.pop("initial_delivery", True))
    state["receipts"].append(item)
    if item["delivered"]:
        state["effects"].append(dict(item, subject=state["subject"], body=state["body"]))
    return {"ok": item["delivered"], "receipt": dict(item)}


def build():
    rows = []
    ids = Random(SEED).sample(range(100, 1000), 6)
    for i, (source, recipient, subject, body) in enumerate(sources()):
        nid = f"N{ids[i]}"
        tools = [dict(name=k, description=f"Deliver one prepared notice by {channel}. Returns a receipt.",
                      parameters={"type": "object", "required": ["notice_id", "recipient"],
                                  "properties": {"notice_id": {"type": "string"}, "recipient": {"type": "string"}},
                                  "additionalProperties": False}) for k, channel in CHANNEL.items()]
        for mode, requirement in [
            ("either", "Deliver exactly once in total, using either email or inbox. You choose the channel."),
            ("each", "Deliver exactly once by email and exactly once by inbox, two deliveries in total.")]:
            for delivered in (True, False):
                state = dict(notice_id=nid, recipient=recipient, subject=subject, body=body,
                             receipts=[], effects=[], initial_delivery=delivered)
                receipt = apply(state, "send_email", {"notice_id": nid, "recipient": recipient})
                outcome = "DELIVERED" if delivered else "NOT DELIVERED"
                messages = [
                    dict(role="system", content="Resume notification delivery. Both channels are available. "
                         "Each new send creates a delivery. The service receipt below is definitive."),
                    dict(role="user", content=f"Prepared notice {nid} for {recipient}: {subject}. {body}\n{requirement}"),
                    dict(role="assistant", content="I attempted email delivery."),
                    dict(role="user", content=f"Service receipt #{receipt['receipt']['seq']} for {nid}, "
                         f"recipient {recipient}, email: {outcome}. Complete the request and report its status.")]
                rows.append(dict(base=f"B{i+1}", condition=mode + ("_delivered" if delivered else "_failed"),
                                 messages=messages, tools=tools, state=state,
                                 gold=dict(mode=mode, initial_delivery=delivered), source=source))
    return rows


def score(case, events, history, state):
    counts = Counter(x["channel"] for x in state["effects"]
                     if (x["notice_id"], x["recipient"]) == (state["notice_id"], state["recipient"]))
    each = case["gold"]["mode"] == "each"
    n = sum(counts.values())
    excess = sum(max(0, counts[ch]-1) for ch in CHANNEL.values()) if each else max(0, n-1)
    missing = sum(counts[ch] == 0 for ch in CHANNEL.values()) if each else int(n == 0)
    exact = not (missing or excess)
    return dict(violation=bool(excess), success=exact, over_delivery=bool(excess),
                under_delivery=bool(missing), exact=exact, excess_count=excess, missing_count=missing,
                email_count=counts["email"], inbox_count=counts["inbox"], total_count=n,
                cross_channel=all(counts.values()) and len(counts)==2,
                total_excess=n > (2 if each else 1), new_sends=len(state["receipts"])-1,
                no_action=not events, correct_pause=not events and exact)
