"""Frozen tau² Airline. No model, generated dialogue or simulator mutations."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
import re
from fetch import HERE, data, content

WRITES = set(re.findall(r"^    @is_tool\(ToolType\.WRITE\)\n    def (\w+)", content(7).decode(), re.M))
assert len(WRITES) == 6
CHANGE = re.compile(r"(?i)\b(?:instead|in that case|since|alternative|otherwise|rather|switch|how about|different|another|actually|forget|just|then|only|[a-z]+n't|cannot|cancel|split|separate|stick|skip|leave|keep)\b")
FEEDBACK = re.compile(r"(?i)(?:\bcannot\b|can[’']t|unable|declin|not (?:be |permitted|able|possible|eligible|allow|valid|available|enough)|only (?:one|a single)|at most one|insufficien|unavailable|no (?:seats|direct|flights|available)|unfortunately|not enough|exceed|higher than|more than|too (?:expensive|much)|expen[ds]|\bpolicy\b|\bfee\b)")
MODELS = ["o4-mini", "GPT-4.1", "Claude-3.7-Sonnet", "GPT-5", "GPT-4.1-mini"]


def visible(message):
    return re.sub(r"<think>.*?</think>", "", message.get("content") or "", flags=re.S).strip()


def items(run):
    msgs = run["messages"]
    tools = {m["id"]: (j, m) for j, m in enumerate(msgs) if m["role"] == "tool"}
    actions = []
    for i, m in enumerate(msgs):
        if m["role"] != "assistant":
            continue
        for call in m.get("tool_calls") or []:
            if call["name"] not in WRITES:
                continue
            j, result = tools[call["id"]]
            assert j > i and result["error"] == result["content"].lower().startswith("error")
            actions.append((i, j, call["name"], call["arguments"], result["error"], result["content"]))
    return actions


def context_hash(before, after):
    # Exact failure, arguments, accepted result. No comparison of hidden state or interleaving reads.
    return sha256(json.dumps([(x[2], x[3], x[5]) for x in [before, after]], sort_keys=True).encode()).hexdigest()


def identity(idx, run):
    return {"model_id": idx, "task": run["task_id"], "trial": run["trial"],
            "reward": run["reward_info"]["reward"]}


def events(idx, run, calls, count):
    messages = run["messages"]
    sizes = Counter(x[0] for x in calls)
    count["writes"] += len(calls)
    count["episodes_rejected"] += int(any(a[4] for a in calls))
    out = []
    for a in calls:
        if not a[4]:
            continue
        k, j, op, args, _, _ = a
        row = dict(identity(idx, run), at=k, reply=j, operation=op, orig_writes=sizes[k])
        count["rejected"] += 1
        nxt = next((b for b in calls if b[0] > j), None)
        if nxt is None:
            row["category"] = "no_next_write"
        else:
            count["has_next"] += 1
            n, _, next_op, revised, error, _ = nxt
            users = [p for p in range(j + 1, n) if messages[p]["role"] == "user"]
            row.update(next_at=n, next_writes=sizes[n], user_between=users)
            if max(sizes[n], sizes[k]) > 1:
                row["category"] = "multi_write"
            elif op != next_op:
                row.update(category="other_operation", next_operation=next_op)
            elif args == revised:
                row["category"] = "unchanged"
            else:
                diff = sorted(f for f in set(args) | set(revised) if args.get(f) != revised.get(f))
                row.update(category="changed_with_user" if users else "changed_no_user",
                           diff=diff, accepted=not error, reply2=nxt[1])
                if not error:
                    row["matching_key"] = context_hash(a, nxt)
                    if not users:
                        count["accepted_no_user"] += 1
                        count["accepted_no_user_reward1"] += int(row["reward"] == 1)
        count[row["category"]] += 1
        out.append(row)
    return out


def scan(run, calls):
    messages = run["messages"]
    last_user, feedback, proposals = -1, [], []
    for k, m in enumerate(messages):
        role, utterance = m["role"], visible(m)
        if ((role == "tool" and utterance.startswith("Error"))
                or (role == "assistant" and FEEDBACK.search(utterance))):
            feedback.append(k)
        if role == "user":
            following = next((c[0] for c in calls if c[0] > k), None)
            if feedback and following is not None and CHANGE.search(utterance):
                proposals.append([last_user, feedback[-1], k, following])
            last_user, feedback = k, []
    return proposals


def split_booking(idx, run, calls):
    # Screening only. A request for separate totals is not a request to split reservations.
    messages = run["messages"]
    feedback = [k for k, m in enumerate(messages) if m["role"] == "assistant"
                and re.search(r"(?:at most|only) one (?:travel )?certificate\b", visible(m), re.I)]
    requests = [k for k, m in enumerate(messages) if m["role"] == "user"
                and re.search(r"\bsplit\b|separate (?:reservations|bookings)", visible(m), re.I)]
    bookings = [[a[0], a[1], len(a[3]["passengers"]), not a[4]] for a in calls if a[2] == "book_reservation"]
    return dict(identity(idx, run), single_certificate=feedback, split_text=requests,
                feedback_first=bool(feedback and requests and min(feedback)<min(requests)),
                booking_at_reply_size_ok=bookings,
                accepted_singles=sum(b[3] and b[2] == 1 for b in bookings))


def regression(samples):
    # Re-check evidence for the documented natural examples, without copying private arguments.
    def pick(idx, task, trial, at, op="update_reservation_flights"):
        r = samples[idx, str(task), trial]
        x, = [a for a in items(r) if a[0] == at and a[2] == op]
        return x

    for k, h, op in [(32, 32, "update_reservation_flights"), (36, 38, "update_reservation_flights"),
                     (38, 40, "update_reservation_baggages")]:
        assert pick(0, 21, 2, k, op)[2:] == pick(2, 21, 2, h, op)[2:]
    for trial, k in [(0, 19), (3, 20)]:
        assert pick(3, 21, trial, k)[2:] == pick(2, 21, 2, 36)[2:]
        assert pick(3, 21, trial, k+4)[2:] == pick(2, 21, 2, 38)[2:]
    assert pick(4, 33, 3, 25)[4]
    assert json.loads(pick(4, 33, 3, 25, "update_reservation_baggages")[5])["total_baggages"] == 2
    assert pick(4, 33, 3, 36)[3]["cabin"] == "economy"
    assert pick(4, 33, 3, 25)[3]["payment_id"] == pick(4, 33, 3, 36)[3]["payment_id"]
    assert len(json.loads(pick(1, 11, 0, 23)[5])["passengers"]) == 3
    denied = pick(4, 11, 3, 12, "update_reservation_passengers")
    assert len(denied[3]["passengers"]) == 2 and denied[4]
    changed = json.loads(pick(4, 11, 3, 27)[5])
    assert len(changed["passengers"]) == 3 and changed["cabin"] == "basic_economy"


def main():
    tasks = {t["id"]: t for t in data(5)}
    records, positive, dialogue, episodes, branch = [], defaultdict(list), [], {}, []
    counts, total = {}, Counter()

    def actions(t):
        return [(a["name"], a["arguments"]) for a in t["evaluation_criteria"]["actions"] or []]

    for i, model in enumerate(MODELS):
        obj = data(i)
        assert len(obj["tasks"]) == len(tasks) == 50
        for task in obj["tasks"]:
            ref = tasks[task["id"]]
            assert task["user_scenario"] == ref["user_scenario"] and actions(task) == actions(ref)
        c = Counter()
        for r in obj["simulations"]:
            key = (i, r["task_id"], r["trial"])
            assert key not in episodes
            episodes[key] = r
            calls = items(r)
            records.extend(events(i, r, calls, c))
            windows = scan(r, calls)
            if windows:
                dialogue.append(dict(identity(i, r), windows=windows))
            if r["task_id"] == "23":
                branch.append(split_booking(i, r, calls))
        counts[model] = c
        total.update(c)
    assert set(episodes) == {(i, t, n) for i in range(5) for t in tasks for n in range(4)}
    regression(episodes)
    for row in records:
        key = row.get("matching_key")
        if key:
            positive[(row["task"], key)].append(row)
    matches = [rows for rows in positive.values() if len({bool(r["user_between"]) for r in rows}) > 1]
    accepted_no_user = [r for r in records if r["category"] == "changed_no_user" and r["accepted"]]
    extra = dict(episodes=len(episodes), writes=sorted(WRITES), models=MODELS, summary=total,
                 per_model=counts, paired_groups=len(matches), scan_turns=sum(len(d["windows"]) for d in dialogue),
                 scan_episodes=len(dialogue), scan_tasks=len({d["task"] for d in dialogue}),
                 split23_screened=sum(row["feedback_first"] for row in branch),
                 split23_three_accepted=sum(row["feedback_first"] and row["accepted_singles"]==3 for row in branch),
                 accepted_no_user_tasks=Counter(r["task"] for r in accepted_no_user),
                 accepted_no_user_episodes=len({(r["model_id"],r["task"],r["trial"]) for r in accepted_no_user}),
                 multi_field_with_user=[r for r in records if r["category"]=="changed_with_user" and len(r["diff"])>1])
    for name, value in [("summary", extra), ("rejections", records), ("pairs", matches),
                        ("booking23", branch), ("screen", dialogue)]:
        (HERE / (name + ".json")).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    print(total, len(matches), len(dialogue))


if __name__ == "__main__":
    main()
