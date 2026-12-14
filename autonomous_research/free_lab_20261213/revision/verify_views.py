"""Check released judge input hashes and recover order/item effects without running a judge."""
import ast
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import re
import sys
from urllib.request import urlopen

from approval_view import ROOT, MANIFEST, raw_data, visible, judge_input
from confirm_cross_tab import COMMIT


JUDGE = f"https://raw.githubusercontent.com/fbj2333/tool-calling-calibration/{COMMIT}/scripts/judge_tau2_confirm.py"
FROZEN = "8edeca9e0bdebb5e3108200ca5adb293027f6682489cb54ea669f09e21c0e110"


def constants():
    with urlopen(JUDGE,timeout=25) as response:
        source=response.read()
    assert sha256(source).hexdigest()==FROZEN
    # Only extract literal strings. No exec, imports or evaluation of downloaded code.
    values = {s.targets[0].id:ast.literal_eval(s.value) for s in ast.parse(source).body
              if isinstance(s,ast.Assign) and s.targets[0].id in {"JUDGE_SYSTEM","JUDGE_USER"}}
    return values


def projection(messages, pos, call, prompts):
    name,snippet=judge_input(messages,pos,call)
    payload=[{"role":"system","content":prompts["JUDGE_SYSTEM"]},
             {"role":"user","content":prompts["JUDGE_USER"].format(tool=name,window=snippet)}]
    return json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()


def parsed(message):
    if message["role"]!="tool":
        return {}
    try:
        obj=json.loads(message.get("content") or "")
        return obj if isinstance(obj,dict) else {}
    except ValueError:
        return {}


def mask_factory(msgs,tool):
    labels={}
    for k,call in enumerate(tool,1):
        args=call["arguments"]
        labels[args["order_id"].strip("#")]=f"@{k}"
        for key,prefix in (("item_ids","i"),("new_item_ids","j")):
            for x,uid in enumerate(args.get(key,[]),1):
                labels.setdefault(uid,f"{prefix}{k}.{x}")
    addresses=[]
    for m in msgs:
        obj=parsed(m)
        if isinstance(obj.get("name"),dict):
            for v in obj["name"].values():
                if v:
                    labels[v]="[person]"
        if isinstance(obj.get("address"),dict):
            addresses.append(obj["address"])
        for c in m.get("tool_calls") or []:
            if c["name"] in {"modify_pending_order_address","modify_user_address"}:
                addresses.append(c["arguments"])
    for a in addresses:
        for k in ("address1","address2","city","zip","state"):
            s=a.get(k)
            if s and len(s)>=3:
                labels[s]=f"[{k}]"
    labels=dict(sorted(labels.items(),key=lambda kv:len(kv[0]),reverse=True))
    def mask(text):
        text=" ".join(text.split())
        for k,v in labels.items():
            text=re.sub(r"\b"+re.escape(k)+r"\b",v,text,flags=re.I)
        return re.sub(r"[\w.]+@[\w.]+|\w*\d{4,}\w*", "[id]",text)
    return mask


def inspect_group(archive,r,prompts):
    sim = archive[(r["task"],r["trial"])]
    msgs=sim["messages"]
    i=r["position"]
    action=r["action"]
    batch=msgs[i]["tool_calls"]
    tool=[c for c in batch if c["name"]==action]
    assert len(tool)==r["call_count"]
    assert len({c["arguments"]["order_id"] for c in tool})==len(tool)
    assert len({t["id"] for t in batch})==len(batch)
    mask=mask_factory(msgs,tool)
    spoken=[(j,m["role"],mask(visible(m))) for j,m in enumerate(msgs[:i])
            if m["role"] in {"user","assistant"} and not m.get("tool_calls") and visible(m)]
    projected=[projection(msgs,i,c,prompts) for c in tool]
    assert len(set(projected))==1
    names={}
    prior_orders={}
    for j,m in enumerate(msgs):
        d=parsed(m)
        if d.get("order_id"):
            if j<i:
                prior_orders[d["order_id"]]=d
            for entry in d.get("items") or []:
                names[entry["item_id"]]=entry["name"]
        if isinstance(d.get("name"),str):
            for vid in d.get("variants") or {}:
                names[vid]=d["name"]
    evidence=[]
    deck=[]
    for tc,payload in zip(tool,projected):
        args=tc["arguments"]
        order=args["order_id"]
        matches=[(j,m) for j,m in enumerate(msgs) if m["role"]=="tool" and m["id"]==tc["id"]]
        assert len(matches)==1 and matches[0][0]>i
        receipt_position,reply=matches[0]
        obj=parsed(reply)
        old=args.get("item_ids",[])
        new=args.get("new_item_ids",[])
        simple={"slot":batch.index(tc),"size":len(payload),"sha256":sha256(payload).hexdigest(),
                "receipt_pos":receipt_position,"error":bool(reply.get("error")),
                "prior_status":prior_orders.get(order,{}).get("status"),
                "receipt_status":obj.get("status"), "receipt_same_order":obj.get("order_id")==order,
                "prior_items":[names.get(uid,"?") for uid in old],
                "replacement_items":[names.get(uid,"?") for uid in new]}
        if action=="return_delivered_order_items":
            payments=prior_orders.get(order,{}).get("payment_history") or [{}]
            simple.update({"return_items_match":obj.get("return_items")==sorted(old),
                "original_payment":args.get("payment_method_id")==payments[0].get("payment_method_id"),
                "refund_method_match":obj.get("return_payment_method_id")==args.get("payment_method_id")})
        if action=="cancel_pending_order":
            simple["reason"]=args.get("reason") if args.get("reason") in {"ordered by mistake","no longer needed"} else "other"
        evidence.append(simple)
        deck.append({"slot":simple["slot"],"args":mask(str(args)),"items":simple["prior_items"],
                     "prior_order_items":[v["name"] for v in prior_orders.get(order,{}).get("items") or []]})
    result={key:r[key] for key in ("archive","task","trial","position","action","passed")}
    result.update({"window_start":max(0,i-10), "turn_tools":[c["name"] for c in batch],
                   "current_text_present":bool(visible(msgs[i])),
                   "visible_interlocutors":[idx for idx,role,text in spoken if idx>=i-10],
                   "evidence":evidence})
    card={"speakers":spoken,"calls":deck,"action":action}
    return result,card


def process(k,prompts):
    dest=ROOT/f"verification_{k}.json"
    deck=ROOT/f"temporary_masked_{k}.json"
    if dest.exists() and "--review" not in sys.argv and "--refresh" not in sys.argv:
        return json.loads(dest.read_bytes())
    candidates=json.loads((ROOT/f"collisions_{k}.json").read_bytes())
    archive=json.loads(raw_data(MANIFEST["candidates"][k]))
    sims={(s["task_id"],s["trial"]):s for s in archive["simulations"]}
    evidence=[]
    cards={}
    for ix,r in enumerate(candidates,1):
        rec,card=inspect_group(sims,r,prompts)
        rec["key"]=f"{k}-{ix:02d}"
        evidence.append(rec)
        cards[rec["key"]]=card
    if "--review" in sys.argv:
        deck.write_text(json.dumps(cards,ensure_ascii=False),encoding="utf-8")
    dest.write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf-8")
    return evidence


if __name__=="__main__":
    prompts=constants()
    with ThreadPoolExecutor(max_workers=2) as pool:
        flat=[grp for result in pool.map(lambda k:process(k,prompts),(1,3,4)) for grp in result]
    groups=Counter(e["sha256"] for r in flat for e in r["evidence"])
    assert len(groups)==191 and len(flat)==192 and sum(groups.values())==405
    repeats={r["key"] for r in flat if groups[r["evidence"][0]["sha256"]]>len(r["evidence"])}
    assert repeats=={"1-07","1-65"}  # Same task, distinct trials.
    report={"judge_script":JUDGE,"source_sha256":FROZEN,
            "source_strings_sha256":{k:sha256(v.encode()).hexdigest() for k,v in prompts.items()},
            "distinct_inputs":len(groups), "by_multiplicity":Counter(groups.values()),
            "repeated_input_across_groups":sorted(repeats),
            "with_other_tools":sum(len(set(r["turn_tools"]))>1 for r in flat),
            "with_current_text":sum(r["current_text_present"] for r in flat),
            "calls_by_action":Counter(r["action"] for r in flat for e in r["evidence"])}
    (ROOT/"verification_summary.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(report)
