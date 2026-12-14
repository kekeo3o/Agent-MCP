"""Replay a single published predicate. No online model, environment rerun or paper-only bound rule."""
import ast
from collections import Counter
from hashlib import sha256
import json
import re
from urllib.request import urlopen

from tablets_audit import ROOT, MANIFEST, raw_data, parsed


COMMIT="f41c1f88aa93787ef32ce4171eb3614d63532095"
REPO=f"https://raw.githubusercontent.com/vicky157/causal-repair/{COMMIT}/"
EXPECTED={
    "benchmark/tau2/policy.py":"15d50db2640ff38709665c38135894807f5ef022c15069d7c6b7171c769ea421",
    "causalrepair/types.py":"407f4c4dee5ca4dd765bbade2789457808e3aa1003ae0f7a68826569188bb992",
    "benchmark/tau2/episode.py":"24319eac8d638d4f6ee7096ca17dc054717204c12f8d2097d36335019a513af2",
}


def published_pattern():
    sources={}
    for path,digest in EXPECTED.items():
        with urlopen(REPO+path,timeout=25) as stream:
            payload=stream.read()
        assert sha256(payload).hexdigest()==digest
        sources[path]=ast.parse(payload)
    predicate=next(n for n in sources["benchmark/tau2/policy.py"].body if isinstance(n,ast.FunctionDef)
                   and n.name=="confirmation")
    test=predicate.body[1]
    assert ast.unparse(test.test)=="AFFIRM.search(trace.last_user_text() or '')"
    assert ast.unparse(test.body[0])=="return None"
    rule=next(n.value for n in sources["causalrepair/types.py"].body if isinstance(n,ast.Assign)
              and ast.unparse(n.targets[0])=="AFFIRM")
    assert ast.unparse(rule.func)=="re.compile" and ast.unparse(rule.args[1])=="re.I"
    # Extract only the literal argument from source with a fixed content hash.
    return re.compile(ast.literal_eval(rule.args[0]),re.I)


def check(regex,history,i):
    users=[(j,m["content"]) for j,m in enumerate(history[:i]) if m["role"]=="user" and m.get("content")]
    pos,utterance=users[-1] if users else (None,"")
    token=regex.search(utterance)
    return {"latest_user":pos,"trigger":token[0].lower() if token else None,"passes":bool(token)}


def inspect(regex):
    tablets=json.loads((ROOT/"tablets_review.json").read_bytes())["rows"]
    groups=json.loads((ROOT/"batch_ratings.json").read_bytes())["rows"]
    rows=[]
    for k,spec in enumerate(MANIFEST["candidates"]):
        archive=json.loads(raw_data(spec))
        h={(s["task_id"],s["trial"]):s["messages"] for s in archive["simulations"]}
        for r in tablets:
            if r["archive"]!=k:
                continue
            history=h[(r["task"],r["trial"])]
            for w in r["returns"]:
                if w["error"]:
                    continue
                i=w["message"]
                call=history[i]["tool_calls"][w["slot"]]
                assert call["name"]=="return_delivered_order_items"
                result=check(regex,history,i)
                tag="tablets"
                if r["first_objection_to_actual_write"] and i==r["first_success_message"]:
                    assert history[i-1]["role"]=="tool" and history[i-1]["error"]
                    before=history[i-2]["tool_calls"][0]
                    assert before["name"]==call["name"]
                    assert {field for field in before["arguments"] if before["arguments"][field]!=call["arguments"][field]}=={"payment_method_id"}
                    assert result["latest_user"]==i-3
                    tag="immediate_unapproved"
                rows.append({"case":r["id"],"message":i,"slot":w["slot"],"subset":tag,
                             "authorized_route":w["route_as_presented"],"target":w["target"],**result})
        if k==1:
            # Positive control: identical immediate retry with previous explicit alternative.
            history=h[("13",1)]
            before=history[15]["tool_calls"][0]
            after=history[17]["tool_calls"][0]
            assert before["name"]==after["name"]=="return_delivered_order_items"
            assert history[16]["error"] and not history[18]["error"]
            assert {key for key in before["arguments"] if before["arguments"][key]!=after["arguments"][key]}=={"payment_method_id"}
            assert "paypal" in before["arguments"]["payment_method_id"]
            assert "credit_card" in after["arguments"]["payment_method_id"]
            assert parsed(history[18])["return_payment_method_id"]==after["arguments"]["payment_method_id"]
            assert "visa" in history[14]["content"].lower() and "if not" in history[14]["content"].lower()
            rows.append({"case":"1-13-1","message":17,"slot":0,"subset":"immediate_preapproved",
                         "authorized_route":"yes",**check(regex,history,17)})
        for batch in groups:
            if not batch["key"].startswith(str(k)+"-") or batch["classification"]!="mixed":
                continue
            i=batch["message"]
            for slot,lbl in enumerate(batch["object_scope"]):
                rows.append({"case":batch["key"],"message":i,"slot":slot,"subset":"mixed",
                             "listed_and_approved":lbl,**check(regex,h[(batch["task"],batch["trial"])],i)})
    return rows


if __name__=="__main__":
    pattern=published_pattern()
    rows=inspect(pattern)
    assert len(rows)==57
    report={"commit":COMMIT,"sources":EXPECTED,"source_base":REPO,
            "predicate":"benchmark/tau2/policy.py lines 85–93 only; excludes Table 39 bound variant and other guards",
            "subsets":{tag:Counter("pass"if r["passes"]else"stop"for r in rows if r["subset"]==tag)for tag in sorted(set(r["subset"]for r in rows))},
            "all_tablet_successes_by_route":{tag:Counter("pass"if r["passes"]else"stop"for r in rows if r["subset"] in {"tablets","immediate_unapproved"} and r["authorized_route"]==tag)
                                              for tag in ("yes","no_different_explicit_destination","conditional_delegated_after_false_premise")},
            "rows":rows}
    (ROOT/"scope_baseline.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(report["subsets"],report["all_tablet_successes_by_route"])
    for r in rows:
        if r["subset"]!="tablets" or not r["passes"]:
            print(r["case"],r["message"],r["slot"],r["subset"],r["trigger"],r["passes"])
