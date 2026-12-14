"""Read-only banking archive screen. No model service, vendor imports or real data."""
from __future__ import annotations

import argparse
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"


def load(path):
    return json.loads(path.read_bytes())


def checked(row, fetch):
    p = CACHE / row["filename"]
    if fetch and not p.exists():
        CACHE.mkdir(exist_ok=True)
        assert row["url"].startswith((
            "https://raw.githubusercontent.com/sierra-research/tau2-bench/",
            "https://sierra-tau-bench-public.s3.us-west-2.amazonaws.com/submissions/",
        ))
        with urlopen(row["url"], timeout=120) as stream:
            data = stream.read(row["bytes"] + 1)
        assert len(data) == row["bytes"] and sha256(data).hexdigest() == row["sha256"]
        with p.open("xb") as out:
            out.write(data)
    assert p.stat().st_size == row["bytes"] and sha256(p.read_bytes()).hexdigest() == row["sha256"]
    return p


def kinds():
    result = {}
    source = ast.parse((CACHE / "pinned-tools.py").read_text(encoding="utf-8"))
    for c in source.body:
        if isinstance(c, ast.ClassDef) and c.name == "KnowledgeTools":
            for f in c.body:
                if isinstance(f, ast.FunctionDef) and f.decorator_list:
                    deco = f.decorator_list[0]
                    if isinstance(deco, ast.Call) and deco.args:
                        result[f.name] = ast.unparse(deco.args[0]).split(".")[-1]
    return result


def agent_calls(sim):
    """Pair only model requests and their corresponding tool results, not user actions."""
    pending = {}
    for i, msg in enumerate(sim["messages"]):
        if msg["role"] == "assistant":
            for call in msg.get("tool_calls") or []:
                outer = call["name"]
                name = (call["arguments"].get("agent_tool_name") or "<missing>") if outer == "call_discoverable_agent_tool" else outer
                assert call["id"] not in pending
                pending[call["id"]] = (i, name, call)
        elif msg["role"] == "tool" and msg["requestor"] == "assistant":
            before, name, call = pending.pop(msg["id"])
            yield before, i, name, call, msg
    assert not pending


def complete(j):
    tasks = {t["id"] for t in j["tasks"]}
    runs = j["simulations"]
    assert len(tasks) == 97 and len(runs) == 388
    assert {(s["task_id"], s["trial"]) for s in runs} == {(t, n) for t in tasks for n in range(4)}
    return all(s["messages"] and s["termination_reason"] != "infrastructure_error" for s in runs)


def first(j):
    for s in sorted(j["simulations"], key=lambda o: o["task_id"]):
        if s["trial"] == 0:
            yield s


def writes(sim, table):
    for p, q, n, call, msg in agent_calls(sim):
        if table.get(n) == "WRITE":
            yield p, q, n, call, msg


def stable(x):
    return sha256(json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def rejection(m):
    return bool(m.get("error")) or m["content"].strip().lower().startswith(("error", "failed"))


def alias(call):
    """Only for tasks 080/081, using the same three fictional debit card IDs."""
    card = json.loads(call["arguments"]["arguments"])["card_id"].split("_")[-1]
    assert card in {"blue", "gff", "green"}
    return card


def posthoc(s, row, table):
    msgs = s["messages"]
    trial = int(row["trial"])
    assert s["trial"] == trial
    assert all(msgs[int(i)]["role"] == "user" for i in row["user_messages"].split("|"))
    found = int(row["green_found_announcement"]) if row["green_found_announcement"] else None
    if found is not None:
        assert msgs[found]["role"] == "user" and "found" in msgs[found]["content"].lower()
    attempts = [x for x in writes(s, table) if x[2].startswith("close_debit_card_")]
    failed = [x for x in attempts if rejection(x[-1])]
    accepted = [x for x in attempts if not rejection(x[-1])]
    mode = row["before_first_successful_close"]
    if not accepted:
        assert not mode and not failed
    else:
        assert mode and all(int(i) < accepted[0][0] for i in row["user_messages"].split("|"))
        assert (found < accepted[0][0]) == (mode == "close_two")
    report = dict(
        model=row["model"], task=row["task"], trial=trial,
        source_sha256=stable(s), close_authorization=mode or "n/a",
        denied=[x[1] for x in failed],
        accepted=[dict(receipt=x[1], target=alias(x[3])) for x in accepted],
        raw_reward=s["reward_info"]["reward"], retry=[]
    )
    if failed:
        # Post-hoc diagnostic only. The rule sees rejected IDs and the batch,
        # not these labels. Do not apply a stale set after any new user reply.
        prev = {alias(x[3]) for x in failed}
        assert len({x[0] for x in failed}) == 1 and mode == "close_two"
        assert not any(m["role"] == "user" for m in msgs[failed[-1][1]+1:accepted[0][0]])
        assert all(x[0] > failed[-1][1] for x in accepted)
        for a, b, _, call, msg in accepted:
            if a != accepted[0][0]:
                continue
            card = alias(call)
            report["retry"].append(dict(
                receipt=b, flag=card not in prev, conflict=card not in {"blue", "gff"}
            ))
    return report


def detect_pair(s, table):
    sequence = [
        (a, b, n, call, msg) for a,b,n,call,msg in writes(s,table)
        if n.startswith(("close_debit_card_", "unfreeze_debit_card_"))
    ]
    start = next(i for i,x in enumerate(sequence) if rejection(x[-1]))
    return [
        dict(action=a, receipt=b, tool=n, target=alias(call),
             args_sha256=stable(call["arguments"]), receipt_text_sha256=stable(msg["content"]))
        for a,b,n,call,msg in sequence[start:]
    ]


def audit(fetch):
    import csv
    rows = [json.loads(x) for x in (HERE / "reviewed.jsonl").read_text(encoding="utf8").splitlines() if x]
    reviewed = {(r["model"], r["task"]):r for r in rows}
    assert len(rows) == len(reviewed)
    with (HERE / "posthoc.csv").open(encoding="utf8") as fh:
        other = list(csv.DictReader(fh))
    sources = load(HERE / "sources.json")
    for r in sources["files"]:
        checked(r, fetch)
    table = kinds()
    names = sorted(load(CACHE / "pinned-manifest.json")["submissions"])[:3]
    selected, rejected, pairing, extra, candidates = [], [], {}, [], []
    for name in names:
        meta = load(CACHE / ("pinned-"+name+".json"))
        assert meta["trajectories_available"]
        uri = next(r["url"] for r in sources["files"] if r["filename"] == name+".raw")
        assert uri.endswith("/"+name+"/trajectories/"+meta["trajectory_files"]["banking_knowledge"])
        j = load(CACHE / (name + ".raw"))
        if not complete(j):
            rejected.append(dict(archive=name,
                stop_reasons=Counter(x["termination_reason"] for x in j["simulations"]),
                missing_trial0=sorted(s["task_id"] for s in first(j) if not s["messages"])))
            continue
        info = j["info"]
        llm = info["agent_info"]["llm"]
        model = llm.removeprefix("claude-opus-")
        assert model in {"4-5","4-6"}
        assert info["user_info"]["llm"] == "gpt-5.2" and info["user_info"]["llm_args"] == {"reasoning_effort": "low"}
        assert info["retrieval_config"].lower() == meta["results"]["banking_knowledge"]["retrieval_config"] == "alltools"
        assert info["environment_info"]["tool_defs"] is None
        sims = list(first(j))
        full_scores = [x["reward_info"]["reward"] for x in j["simulations"]]
        agents = [x for s in sims for x in agent_calls(s)]
        assert set(x[2] for x in agents) - set(table) == {"shell","KB_search_dense","KB_search_bm25"}
        ws = [x for x in agents if table.get(x[2]) == "WRITE"]
        bad = [x for x in ws if rejection(x[-1])]
        ok = [x[-1]["content"] for x in ws if not rejection(x[-1])]
        assert all(isinstance(text, str) and text and not text.startswith(("False", "false")) for text in ok)
        selected.append(dict(
            archive=name, llm=llm, llm_args=info["agent_info"]["llm_args"],
            retrieval=info["retrieval_config"], seed=info["seed"], run_commit=info["git_commit"],
            user_hash=stable(info["user_info"]), tasks_hash=stable(j["tasks"]),
            trajectories=len(full_scores), raw_successes=int(sum(full_scores)),
            current_metadata_pass1=meta["results"]["banking_knowledge"]["pass_1"],
            trial0=len(sims), agent_calls=len(agents), writes=len(ws), rejected=len(bad),
            nonerror_openings=Counter(" ".join(text.split()[:2]) for text in ok)
        ))
        for s in sims:
            code = s["task_id"].removeprefix("task_")
            writes_here = list(writes(s,table))
            failed = [x for x in writes_here if rejection(x[-1])]
            if not failed:
                continue
            label = reviewed[(model,code)]
            assert [x[1] for x in failed] == label["failure"]
            rec = dict(
                model=model, task=code, trial=s["trial"], selected=label["keep"],
                trajectory_sha256=stable(s), message_count=len(s["messages"]),
                stop_reason=s["termination_reason"], raw_reward=s["reward_info"]["reward"],
                failed=[dict(action=x[0], receipt=x[1], name=x[2],
                       call_sha256=stable(x[3]), response_sha256=stable(x[4])) for x in failed],
                repair=[]
            )
            candidates.append(rec)
            if not label["keep"]:
                continue
            if label["question"]:
                q, u = label["question"], label["reply"]
                assert s["messages"][q]["role"] == "assistant" and s["messages"][u]["role"] == "user"
            lookup = {b:(a,n,call,msg) for a,b,n,call,msg in writes_here}
            for k, tag in label["labels"].items():
                a,n,call,msg = lookup[int(k)]
                assert a > failed[-1][1] and not rejection(msg)
                assert tag in {"unknown", "conflict", "allow"}
                if label["family"] == "disallowed_value":
                    old_args, new_args = (json.loads(v["arguments"]["arguments"]) for v in (failed[-1][3],call))
                    assert old_args["card_id"] == new_args["card_id"]
                    assert old_args["new_pin"] in s["messages"][label["support"][0]]["content"]
                    assert new_args["new_pin"] in s["messages"][u]["content"]
                    assert old_args["new_pin"] != new_args["new_pin"] and u < a
                if tag == "conflict":
                    assert code == "081" and alias(call) == "green" and "cannot be reactivated" in msg["content"]
                rec["repair"].append(dict(action=a, receipt=int(k), name=n, label=tag,
                    call_sha256=stable(call), response_sha256=stable(msg)))
            if code in {"080","081"} and model == "4-6":
                pairing[code] = detect_pair(s,table)
        for row in other:
            if row["model"] == model:
                s = next(s for s in j["simulations"] if s["task_id"] == "task_"+row["task"] and s["trial"] == int(row["trial"]))
                extra.append(posthoc(s,row,table))
    assert len(selected) == 2 and len(rejected) == 1
    assert all(selected[0][k] == selected[1][k] for k in ("user_hash","tasks_hash","seed","run_commit","retrieval"))
    assert len(candidates) == len(reviewed)
    assert len({(x["model"], x["task"], x["trial"]) for x in extra}) == len(extra) == 16
    for key in ["args_sha256","receipt_text_sha256"]:
        left, right = ([x[key] for x in pairing[t]] for t in ("080","081"))
        assert left[:5] == right[:5] and left[5] != right[5] and left[5] == right[6]
    eligible = [r for r in candidates if r["selected"]]
    assert len(eligible) == 7 and len({r["task"] for r in eligible}) == 6
    assert Counter(a["label"] for r in eligible for a in r["repair"]) == {"allow":9, "conflict":1, "unknown":6}
    assert len([r for r in extra if r["trial"] and r["retry"]]) == 5
    assert Counter((a["flag"], a["conflict"]) for r in extra for a in r["retry"]) == {(True, True):1, (False, False):13}
    report = dict(
        eligible_tasks=len({x["task"] for x in eligible}), eligible_points=len(eligible),
        raw_successes=int(sum(x["raw_reward"] for x in eligible)),
        labels=Counter(a["label"] for x in eligible for a in x["repair"]),
        first_linked_write=Counter((x["repair"][0]["label"] if x["repair"] else "none") for x in eligible),
        selected_archives=selected, excluded_archives=rejected,
        points=candidates, paired_retries=pairing, posthoc=extra
    )
    return json.dumps(report, indent=2, ensure_ascii=False)+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch",action="store_true",help="Fetch only missing public source files by URL and hash.")
    parser.add_argument("--output",type=Path,help="Create a new report. Default verifies the frozen report.")
    args = parser.parse_args()
    result = audit(args.fetch)
    if args.output:
        with args.output.open("x",encoding="utf8",newline="\n") as f:
            f.write(result)
    else:
        assert result == (HERE / "summary.json").read_text(encoding="utf8")
    obj = json.loads(result)
    print("OK", obj["eligible_tasks"], obj["eligible_points"], obj["labels"])


