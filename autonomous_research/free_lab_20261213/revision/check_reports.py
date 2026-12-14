"""Cross-check aggregate denominators. --archives additionally reconstructs all judge inputs."""
from collections import Counter,defaultdict
from hashlib import sha256
import json,sys

from aggregate import dataset,summary as human
from approval_view import ROOT,MANIFEST,raw_data,WRITES,summary as retail
from batch_ratings import counts,review
from tablets_audit import prepare,report
from verify_views import constants,projection,parsed


def projections():
    prompts=constants()
    views=defaultdict(list)
    empty=[]
    for k,spec in enumerate(MANIFEST["candidates"]):
        data=json.loads(raw_data(spec))
        for sim in data["simulations"]:
            history=sim["messages"]
            receipts={m["id"]:m for m in history if m["role"]=="tool"}
            for i,m in enumerate(history):
                if m["role"]!="assistant":
                    continue
                for slot,c in enumerate(m.get("tool_calls") or []):
                    if c["name"] not in WRITES:
                        continue
                    key=(k,sim["task_id"],sim["trial"],i,c["name"])
                    record=(key,json.dumps(c["arguments"],sort_keys=True))
                    views[projection(history,i,c,prompts)].append(record)
                    if c["arguments"].get("item_ids")==[]:
                        receipt=receipts[c["id"]]
                        empty.append({"batch":key,"slot":slot,"error":receipt["error"],
                                      "status":parsed(receipt).get("status")})
    cross=[]
    for payload,records in views.items():
        keys={k for k,args in records}
        if len(keys)>1:
            cross.append({"sha256":sha256(payload).hexdigest(),"keys":sorted(keys),
                          "distinct_arguments":len({args for k,args in records})})
    different={sha256(payload).hexdigest()for payload,v in views.items() if len({args for k,args in v})>1}
    checked={r["message_sha256"]for r in review()}
    assert different==checked
    return {"judgements":sum(map(len,views.values())),"unique":len(views),
            "multiplicity":Counter(map(len,views.values())),"cross":cross,"empty_items":empty,
            "distinct_with_different_arguments":len(different),
            "additional_aliases_outside_the_192_groups":len(different-checked)}


def checks():
    assert human()==dataset("human_followup")
    events=dataset("confirm_cross_tab")
    groups=events["groups"]
    positive=[r for r in groups if r["C_F"]>r["U_P"]]
    negative=[r for r in groups if r["C_F"]<r["U_P"]]
    assert len(positive)==15 and len(negative)==3
    assert sum(r["U_P"] for r in negative)==128 and sum(r["U_P"] for r in positive)==31
    assert sum(r["U_P"]>0 for r in positive)==9
    assert sum(dataset("reason_review")["codes"].values())==events["all"]["U_P"]==159
    retail_rows=[dict(r,archive=k)for k in range(5)for r in dataset(f"retail_view_{k}")["rows"]]
    assert retail(retail_rows)==dataset("retail_summary")["all"]
    assert len({(r["archive"],r["task"],r["trial"])for r in retail_rows})==2048
    groups=review()
    assert counts(groups)==dataset("batch_ratings")["summary"]["all"]
    assert len({r["message_sha256"]for r in groups})==191
    assert len(groups)==192 and sum(r["n"]for r in groups)==405
    assert sum(r["passed"]for r in groups)==135
    assert sum(r["identical_view_diff_args"]for r in retail_rows)==405
    assert sum(r["identical_view_diff_args"] and not r["receipt_error"]for r in retail_rows)>0
    assert len({r["task"]for r in retail_rows if "same_with_arguments" in r and not r["qualifier_in_reply"]})==20
    assert dataset("scope_baseline")["subsets"]["immediate_unapproved"]=={"pass":4}
    if "--archives" in sys.argv:
        result=projections()
        (ROOT/"all_inputs.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
        assert result["judgements"]==len(retail_rows)
        assert result["unique"]==3408 and len(result["cross"])==3
        assert report(*prepare())==dataset("tablets_review")
    print("Checks passed.")


if __name__=="__main__":
    checks()
