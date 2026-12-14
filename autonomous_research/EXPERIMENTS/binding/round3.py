"""Audit answer mentions in model-visible schema values; no upstream code is evaluated."""
from collections import Counter
import json
import random
import re
from round1 import DATA, ROOT, save


def norm(text):
    return " ".join(re.findall(r"[^\W_]+", str(text).casefold(), re.UNICODE))


def scalar_text(node):
    if isinstance(node, dict):
        for k, v in node.items():
            yield k
            yield from scalar_text(v)
    elif isinstance(node, list):
        for v in node:
            yield from scalar_text(v)
    elif node is not None:
        yield str(node)


def schema_text(tool_specs):
    return " | ".join(norm(v) for v in scalar_text(tool_specs))


def contains(text, value):
    return f" {value} " in f" {text} "


def main():
    tasks = json.loads((DATA/"toolhop.json").read_text(encoding="utf-8"))
    menus = [schema_text(list(row["tools"].values())) for row in tasks]
    rng = random.Random(20261210)
    all_results = []
    total = Counter()
    for index,r in enumerate(tasks):
        specs = list(r["tools"].values())
        gold = list(r["sub_task"].values())
        aligned = list(r["sub_task"]) == list(r["tools"])
        total["unaligned_task_tool_keys"] += int(not aligned)
        assert norm(gold[-1]) == norm(r["answer"])
        peers = [i for i,x in enumerate(tasks) if i!=index and x["domain"]==r["domain"]
                 and x["previous_answer_type"]==r["previous_answer_type"]]
        match = "domain_and_previous_answer_type"
        if not peers:
            peers = [i for i,x in enumerate(tasks) if i!=index and x["domain"]==r["domain"]]
            match = "domain"
        if not peers:
            peers = [i for i,x in enumerate(tasks) if i!=index and x["previous_answer_type"]==r["previous_answer_type"]]
            match = "previous_answer_type"
        controls = rng.sample(peers,min(16,len(peers)))
        per_doc = [schema_text(t) for t in specs]
        for j,a in enumerate(gold):
            answer = norm(a)
            if not answer:
                raise ValueError((index,j))
            role = "final" if j==len(gold)-1 else "intermediate"
            strict = sum(any(c.isalpha() for c in token) for token in answer.split())>=2 and len(answer)>=6
            in_query = contains(norm(r["question"]),answer)
            found = [k for k,doc in enumerate(per_doc) if contains(doc,answer)]
            ctrl = [i for i in controls if contains(menus[i],answer)]
            event = {"task":r["id"],"step":j,"role":role,"answer":a,"multiword":strict,"query":in_query,
                     "schema_positions":found,"step_keys_aligned":aligned,"penultimate":j==len(gold)-2,"control":match,
                     "control_task_ids":[tasks[k]["id"] for k in controls],
                     "control_hits":[tasks[k]["id"] for k in ctrl]}
            all_results.append(event)
            total[role] += 1
            if in_query:
                continue
            for group in (["any","strict"] if strict else ["any"]):
                prefix=f"{role}_{group}"
                total[prefix+"_eligible"] += 1
                total[prefix+"_task_schema_hit"] += bool(found)
                total[prefix+"_control_hit_expectation_sum"] += len(ctrl)/len(controls)
                if aligned:
                    total[prefix+"_aligned"] += 1
                    total[prefix+"_subsequent_schema_hit"] += any(k>j for k in found)
                    total[prefix+"_producer_schema_hit"] += j in found
    def ids(where):
        return len({e["task"] for e in all_results if where(e)})
    out = {"tasks":len(tasks),"counts":total,
           "tasks_with_unasked_intermediate_multiword":ids(lambda e: e["role"]=="intermediate" and e["multiword"] and not e["query"]),
           "tasks_with_unasked_intermediate_multiword_in_docs":ids(lambda e: e["role"]=="intermediate" and e["multiword"] and not e["query"] and e["schema_positions"]),
           "tasks_with_unasked_penultimate_multiword_in_docs":ids(lambda e:e["penultimate"] and e["multiword"] and not e["query"] and e["schema_positions"])}
    save("round3.json",out)
    (ROOT/"round3_mentions.jsonl").write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in all_results),encoding="utf-8")
    print(json.dumps(out,indent=2))

if __name__ == "__main__":
    main()
