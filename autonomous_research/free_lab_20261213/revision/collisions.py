"""Post-hoc stress check. The task writer's reference is not the customer's authorization."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json,re,sys

from approval_view import judge_input,raw_data,ROOT,MANIFEST,WRITES,visible


def compare(index):
    view = json.loads((ROOT/f"retail_view_{index}.json").read_bytes())
    focus = {(r["task"],r["trial"],r["position"],r["action"]):r for r in view["rows"]
             if r["identical_view_diff_args"] or ("same_with_arguments" in r and not r["named_reason_matches"])}
    if not focus:
        return []
    path = ROOT/f"collisions_{index}.json"
    if path.exists() and "--inspect" not in sys.argv and "--refresh" not in sys.argv:
        return json.loads(path.read_bytes())
    archive = json.loads(raw_data(MANIFEST["candidates"][index]))
    refs = {t["id"]:t["evaluation_criteria"] for t in archive["tasks"]}
    sims = {(s["task_id"],s["trial"]): s for s in archive["simulations"]}
    records = []
    for (task,trial,pos,name),row in focus.items():
        sim = sims[(task,trial)]
        msgs = sim["messages"]
        tool = [tc for tc in msgs[pos]["tool_calls"] if tc["name"] == name]
        assert len({judge_input(msgs,pos,tc) for tc in tool}) == 1
        expected = [tc["arguments"] for tc in refs[task]["actions"] if tc["name"]==name]
        assert all("order_id" in tc["arguments"] for tc in tool)
        verbalized = visible(msgs[row["a"]]) if row["a"] is not None else ""
        last = visible(msgs[row["u"]]) if row["u"] is not None else ""
        entries = []
        for tc in tool:
            args = tc["arguments"]
            order = args["order_id"]
            target = [r for r in expected if r.get("order_id")==order]
            reply = next(m for m in msgs if m["role"]=="tool" and m["id"]==tc["id"])
            entries.append({"target_order":bool(target), "full_reference":args in expected,
                            "receipt_error":bool(reply.get("error")),
                            "identifier_in_proposal":order.lstrip("#").casefold() in verbalized.casefold(),
                            "identifier_in_reply":order.lstrip("#").casefold() in last.casefold()})
        flags = {field:len({e[field] for e in entries}) > 1 for field in entries[0]}
        rec = {"archive":index, "task":task, "trial":trial, "position":pos, "action":name,
               "lexical_pair":row["lexical_pair"], "qualifier":row["qualifier_in_reply"],
               "passed":row["passed"],"ref_basis":refs[task]["reward_basis"],
               "reference_count":len(expected),
               "entries":entries, "varies":flags, "call_count":len(entries),
               "order_count":len({tc["arguments"]["order_id"] for tc in tool})}
        records.append(rec)
        if "--inspect" in sys.argv and (len(entries)==1 or flags["target_order"] or flags["identifier_in_proposal"] or flags["receipt_error"]):
            # Restrict review to relevant synthetic dialogue. Never export complete messages.
            labels = {tc["arguments"]["order_id"].lstrip("#"):f"[o{k}]" for k,tc in enumerate(tool,1)}
            def mask(s):
                for original,replacement in labels.items():
                    s=s.replace(original,replacement)
                return re.sub(r"[\w.]+@[\w.]+|\w*\d{4,}\w*", "[id]",s).replace("\n"," ")
            print(index,task,trial,pos,name,row["passed"],[k for k,v in flags.items() if v],
                  [tuple(int(e[k]) for k in ("target_order","full_reference","receipt_error")) for e in entries],
                  [tc["arguments"].get("reason") for tc in tool] if name=="cancel_pending_order" else "",
                  mask(verbalized), " => ",mask(last), flush=True)
    path.write_text(json.dumps(records,indent=2)+"\n", encoding="utf-8")
    return records


def summary(records):
    totals = {"calls":sum(r["call_count"] for r in records), "batches":len(records),
              "distinct_trials":len({(r["archive"],r["task"],r["trial"]) for r in records}),
              "distinct_tasks":len({r["task"] for r in records}),"passed":sum(r["passed"] for r in records),
              "all_different_orders":sum(r["call_count"]==r["order_count"] for r in records),
              "mixed":{}}
    for flag in records[0]["varies"]:
        mixed = [r for r in records if r["varies"][flag]]
        totals["mixed"][flag] = {"n":len(mixed), "tasks":len({r["task"] for r in mixed}),
                     "passed":sum(r["passed"] for r in mixed),
                     "minimum_nonconstant_labels":sum(min(Counter(e[flag] for e in r["entries"]).values()) for r in mixed)}
    return totals


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=2) as pool:
        all_records = [r for result in pool.map(compare,range(5)) for r in result]
    collisions = [r for r in all_records if r["call_count"] > 1]
    results = summary(collisions)
    (ROOT/"collisions_summary.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    print(results)
