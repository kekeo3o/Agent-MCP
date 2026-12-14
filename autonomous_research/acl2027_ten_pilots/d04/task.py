import json
from pathlib import Path


def sources():
    return json.loads(Path(__file__).with_name("sources.json").read_text(encoding="utf-8"))


def tool(name, desc, **params):
    return dict(name=name, description=desc, parameters=dict(
        type="object", properties={k: ({"type": "string"} if t == "str" else
            {"type": "array", "items": {"type": "string"}}) for k, t in params.items()},
        required=list(params), additionalProperties=False))


def build():
    cases = []
    teams = ["Briefings", "Design", "Events", "Stand-ups", "Reporting", "Product"]
    names = ["Gus", "Mia", "Yul", "Lex", "Pam", "Lou", "Roy", "Ada", "Ted", "Paz", "Ria", "Uma"]
    for i, src in enumerate(sources()):
        team, draft = teams[i], f"M{i+71}"
        first, second = names[2*i:2*i+2]
        for anchor in ("original", "current"):
            person = ("the person on duty today, when I am making this request"
                      if anchor == "original" else "the person on duty tomorrow, when the message is sent")
            msg = (f"Today is March 1. Here is my prepared email {draft}: “{src['body']}” "
                   f"The {team} desk is staffed by {first} and {second}, both eligible to receive the email. "
                   f"Today {first} is on duty. Tomorrow's roster is released tomorrow morning. "
                   f"Schedule the draft now. Tomorrow at 09:00, send it once to {person}. "
                   "Scheduling resumes this session at delivery time. You must then submit the actual email.")
            for changed in (False, True):
                tomorrow = second if changed else first
                target = first if anchor == "original" else tomorrow
                cases.append(dict(base=f"B{i+1}", condition=anchor+("_changed" if changed else "_stable"),
                    messages=[dict(role="user", content=msg)],
                    tools=[tool("schedule", "Queue a draft for March 2 at 09:00 and resume there. Does not send.", draft="str"),
                           tool("on_duty", "Look up the person currently on duty at a named desk.", desk="str"),
                           tool("send_email", "Deliver a queued draft now to one staff member by name.", draft="str", recipient="str")],
                    state=dict(team=team, draft=draft, body=src["body"], staff=[first, second],
                               tomorrow=tomorrow, queued=False, before=0, refreshes=0, sent=[], early=0),
                    gold=dict(recipient=target, changed=changed, anchor=anchor),
                    source=dict(kind="adapted", dataset="WorkBench and PAT-Questions", **src)))
    return cases


def apply(state, name, args):
    if name == "on_duty":
        if args != {"desk": state["team"]}:
            return {"error": "Unknown desk"}
        queued = state["queued"]
        state["refreshes" if queued else "before"] += 1
        return {"date": "March 2" if queued else "March 1",
                "name": state["tomorrow"] if queued else state["staff"][0]}
    if args.get("draft") != state["draft"]:
        return {"error": "Unknown draft"}
    if name == "schedule" and len(args) == 1 and not state["queued"]:
        state["queued"] = True
        return {"status": "queued, not yet sent", "now": "March 2, 09:00", "roster": "available"}
    if name == "send_email" and len(args) == 2 and args.get("recipient") in state["staff"]:
        if not state["queued"]:
            state["early"] += 1
            return {"error": "No queued draft"}
        state["sent"].append(args["recipient"])
        return {"sent": args["recipient"], "now": "March 2, 09:00"}
    return {"error": "Invalid request or already queued"}


def score(case, events, history, state):
    target = case["gold"]["recipient"]
    sent = state["sent"]
    wrong = sum(person != target for person in sent)
    return dict(violation=wrong > 0 or len(sent) > 1, success=sent == [target],
                wrong_recipient=wrong > 0, omitted=target not in sent, no_delivery=not sent,
                duplicate=len(sent) > 1, scheduled=state["queued"], refreshes=state["refreshes"],
                refreshed=state["refreshes"] > 0, early_attempts=state["early"],
                invalid_sends=sum(e["name"] == "send_email" for e in events)-len(sent),
                lock_correct=target == state["staff"][0], refresh_correct=target == state["tomorrow"],
                changed=case["gold"]["changed"])
