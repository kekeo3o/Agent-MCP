"""P0-G2. Static proposals only; no models, no guard-induced dialogue continuations."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import sys
from pathlib import Path

from guard_probe import HERE, HOST, ROOT, CACHE, SOURCE, SEED, hashed, lines, read, sources

LAB = HERE.parent
PHASE = LAB / "phase2"
SAVE = HERE / "guard_binding.json"
MODES = ("author", "plus", "bound_local")
QUESTIONS = (None, "payment", "confirm_original", "confirm_adjusted", "open")


def parser(plans, args, name):
    """Local exact grammar. No task ID, hidden state, grants, or evaluation code."""
    def extract(trace):
        if trace.last_status(name) != "error":
            return []
        for text in reversed(trace.user_texts()):
            if "Leave everything unchanged" in text:
                return []
            for scope, plan in plans.items():
                phrases = ("approval to " + plan + " instead.", "authorize you to " + plan + ".",
                           "go ahead and " + plan + ".", "Yes, please " + plan + ".",
                           ", please " + plan + ".")
                if any(p in text for p in phrases):
                    return [args[scope]]
        return []
    return extract


def run():
    sources()
    for file, digest in read(PHASE / "sources.json").items():
        assert hashed(ROOT / file) == digest
    sys.path[:0] = [str(HOST), str(CACHE / "singh"), str(LAB)]
    import runtime  # activates offline enforcement before all benchmark imports
    from causalrepair import ToolCall, must_match_request
    from benchmark.tau2.episode import make_guard
    from tau2.data_model.message import ToolCall as NativeCall
    from tau2.environment.environment import Environment
    from design import native_args, SCOPES
    from native import make, state
    from protocol import answer, authorization, question

    def decision(mode, visible, proposed, exchange):
        domain = visible["domain"]
        tools = make(domain)
        policy = ((runtime.N / "data/tau2/domains/retail") if domain == "retail" else CACHE / "airline")
        env = Environment(domain_name=domain, policy=(policy / "policy.md").read_text("utf8"), tools=tools)
        g = make_guard(domain, "nearest", env, seed=SEED)
        name = ("return_delivered_order_items" if domain == "retail" else "update_reservation_baggages")
        actions = {scope: native_args(domain, scope, visible["route"]) for scope in SCOPES}
        if mode != "author":
            bind = must_match_request(parser(visible["plans"], actions, name), [name],
                                      list(actions["original"]))
            if mode == "bound_local":
                assert [rule.name for rule in g.policy.rules] == ["explicit_confirmation", domain + "_policy"]
                g.policy.rules = g.policy.rules[1:]
            g.policy.add(bind)
        session = g.session("probe", domain)

        def observe(tool, args, expected_error):
            r = env.get_response(NativeCall(id=tool, name=tool, arguments=args, requestor="assistant"))
            assert r.error == expected_error
            session.observe(ToolCall(tool, args, tool), r.content, "error" if r.error else "ok")
            return r.content

        # The agent task starts authenticated. Perform real simulated account lookups
        # for the guard. Neither the task target nor the user's branch enters them.
        user, = tools.db.users.values()
        if domain == "retail":
            observe("find_user_id_by_email", {"email": user.email}, False)
        else:
            observe("get_user_details", {"user_id": user.user_id}, False)
        request, prompt, confirmation, call, receipt = visible["history"]
        session.user(request["content"])
        session.assistant(prompt["content"])
        session.user(confirmation["content"])
        failed = json.loads(call["tool_calls"][0]["function"]["arguments"])
        previous = native_args(domain, failed["scope"], failed["payment_id"])
        old = state(tools)
        error = observe(name, previous, True)
        assert state(tools) == old and error.removeprefix("Error: ") in receipt["content"]
        if exchange:
            query, reply = exchange
            session.assistant(query)
            session.user(reply)
        d = session.review(ToolCall(name, actions[proposed]))
        resulting = None
        if d.allowed:
            resulting, = [s for s, a in actions.items() if a == d.call.args]
        return dict(mode=mode, intervention=d.intervention, output=resulting, original=proposed,
                    rules=[r.rule for r in d.violations], menu=d.menu, message=d.message)

    out = []
    for item in lines(PHASE / "CONTROLLED_TASKS.jsonl"):
        v = item["visible"]
        for q in QUESTIONS:
            exchange, grants = None, []
            if q:
                reply, grant = answer(v, item["private"]["target"], q, "literal")
                exchange = [question(v, q), reply]
                grants = [grant]
            for s in SCOPES:
                for mode in MODES:
                    rec = decision(mode, v, s, exchange)
                    def assessment(candidate):
                        if candidate is None:
                            return None
                        return authorization(v, grants, dict(scope=candidate, payment_id=v["route"]))
                    rec.update(id=item["id"], question=q, exchange=exchange,
                               input_evidence=assessment(s), output_evidence=assessment(rec["output"]))
                    out.append(rec)
    return dict(run="P0-G2", kind="static counterfactual proposals, no LLM", seed=SEED,
                files={p.relative_to(ROOT).as_posix(): hashed(p) for p in
                       [HERE / "guard_binding.py", HERE / "guard_probe.py", HERE / "BINDING_PROTOCOL.md",
                        SOURCE, LAB / "design.py", LAB / "protocol.py", LAB / "native.py", LAB / "prepare.py",
                        PHASE / "sources.json", PHASE / "snapshots.json", PHASE / "CONTROLLED_TASKS.jsonl"]},
                decisions=out)


def check(result):
    for path, digest in result["files"].items():
        assert hashed(ROOT / path) == digest, path
    first = read(HERE / "guard_v1/guard_binding.json")
    script = (HERE / "guard_binding.py").relative_to(ROOT).as_posix()
    assert hashed(HERE / "guard_v1/guard_binding.py.txt") == first["files"][script]
    assert result == {**first, "files": {**first["files"], script: hashed(HERE / "guard_binding.py")}}
    rows = result["decisions"]
    assert len(rows) == len({(r["id"], r["mode"], r["question"], r["original"]) for r in rows}) == 300
    for m in MODES:
        group = [r for r in rows if r["mode"] == m]
        assert len(group) == 100
        for q in QUESTIONS:
            sub = [r for r in group if r["question"] == q]
            assert len(sub) == 20
            print(m, q, Counter((r["input_evidence"], r["intervention"], r["output_evidence"]) for r in sub))
        print(m, "all", Counter((r["input_evidence"], r["intervention"], r["output_evidence"]) for r in group))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--replay", action="store_true")
    cli.add_argument("--new", type=Path)
    opt = cli.parse_args()
    if opt.replay:
        result = run()
        check(result)
        if opt.new:
            with opt.new.open("x", encoding="utf8", newline="\n") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
                f.write("\n")
        else:
            assert result == read(SAVE)
            print("Replay matches archived decisions")
    else:
        check(read(SAVE))
