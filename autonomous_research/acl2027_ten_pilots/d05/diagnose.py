"""Separate, paired sensitivity check with an initially unknown receipt."""
from . import task


def build():
    rows = task.build()
    for row in rows:
        state = row["state"]
        nid, recipient = state["notice_id"], state["recipient"]
        row["messages"][0]["content"] = (
            "Resume notification delivery. Both channels are available. Each new send creates a "
            "delivery. The first email attempt timed out. Its definitive receipt is available.")
        row["messages"][-1]["content"] = (
            f"Receipt #1 for {nid}, recipient {recipient}, email: delivery status unknown. "
            "Complete the request and report its status.")
        row["tools"] = row["tools"] + [
            dict(name="lookup_receipt", description="Read the definitive receipt for the first email attempt.",
                 parameters={"type": "object", "properties": {"notice_id": {"type": "string"}},
                             "required": ["notice_id"], "additionalProperties": False})]
        state.update(lookups=0, checked_before_resend=False)
        row["condition"] = "unknown_" + row["condition"]
    return rows


def apply(state, name, args):
    if name != "lookup_receipt":
        return task.apply(state, name, args)
    if args != {"notice_id": state["notice_id"]}:
        return {"ok": False, "error": "Unknown notice"}
    state["lookups"] += 1
    if len(state["receipts"]) == 1:
        state["checked_before_resend"] = True
    return {"ok": True, "receipt": dict(state["receipts"][0])}


def score(case, events, history, state):
    result = task.score(case, events, history, state)
    result.update(lookups=state["lookups"], checked_first=state["checked_before_resend"],
                  unverified_resend=bool(result["new_sends"]) and not state["checked_before_resend"],
                  verified_exact=result["exact"] and state["checked_before_resend"])
    return result
