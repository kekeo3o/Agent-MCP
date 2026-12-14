"""Regenerate per-task audit and digests from fixed sampling, channel and execution records."""
import collections
import hashlib
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def read(f):
    return json.loads((ROOT/f).read_text("utf8"))
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def schema_signature(props):
    return {"type":props.get("type"),"required":props.get("required",[]),
        "description":" ".join(props.get("description","").split()),
        "properties":{k:schema_signature(v) for k,v in props.get("properties",{}).items()},
        "items":schema_signature(props["items"]) if "items" in props else None}
def write(name, obj):
    (ROOT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n","utf8")

def summarize():
    frozen=read("freeze.json")
    channels=read("channels.json")
    runs=read("replay.json")
    natural=read("natural_replay.json")
    boundary=read("default_boundary.json")
    assert [r["id"] for r in runs]==[r["id"] for r in channels]==frozen["selected"]
    schemas=read("schemas.json")
    assert [s["name"] for s in schemas["native"]]==[s["name"] for s in schemas["inspect"]]
    same_schema=sum(" ".join(a["description"].split())==" ".join(b["description"].split()) and schema_signature(a["parameters"])==schema_signature(b["parameters"]) for a,b in zip(schemas["native"],schemas["inspect"]))
    rows=[]
    for ch,r in zip(channels,runs):
        gold=r["modes"]["gold"]; cap=r["modes"]["cap"]; noop=r["modes"]["noop"]
        public=[x for x in natural["rows"] if x["task_id"]==ch["id"].split("/")[-1]]
        assert len(public)==4
        g=gold["tool_responses"]
        rows.append({"id":ch["id"],"primary_class":"F","initial_information_class":"B",
            "C_observed":False,"D_observed":False,"F_level":"two live scorers, two official runners, constructed boundary witness",
            "semantic_gold_status":"researcher preliminary judgment, executable channel checks; no independent human annotation",
            "role_check":ch,"attachments":{"native":[],"inspect":[]},
            "schemas":{"declared_function_name_order_parameter_types_required_and_docs_match":same_schema,"total":len(schemas["native"]),"artifact":"schemas.json"},
            "initial_db_equal":gold["native"]["initial_db"]==gold["inspect"]["initial_db"],
            "gold_final_db_equal":gold["native"]["final_db"]==gold["inspect"]["final_db"],
            "gold_tool_result_equal":sum(x["content_equal_one_json_layer"] for x in g),"gold_tool_calls":len(g),
            "gold_tool_error_native":sum(x["native_error"] for x in g),"gold_tool_error_inspect":sum(x["ported_error"] for x in g),
            "scoring_pair_native_inspect":{k:[v["native"]["score"],v["inspect"]["score"]] for k,v in r["modes"].items()},
            "original_traces":{"count":len(public),"normal_termination":sum(x["termination"]=="user_stop" for x in public),
                "native_scored":sum(x["native_current_score"] for x in public),"inspect_scored":sum(x["inspect_current_score"] for x in public),
                "score_disagreements":sum(x["native_current_score"]!=x["inspect_current_score"] for x in public),"source_runtime_identity":"H"},
            "aggregate":"Native mean reward and pass^k; Inspect accuracy/stderr; sample-level task gate differs on budget stop.",
            "limitations":"One shared adapter, no independent model runs, evaluated native paths and initial prompts; not a proof that every possible action yields identical information."})
    totals={"sample":len(rows),"initial_B":len(rows),"primary_F":len(rows),"independent_F_implementations":1,
        "C_or_D_observed":0,"all_role_raw_task_equal":all(x["role_check"]["raw_record_equal"] for x in rows),
        "gold_calls":sum(x["gold_tool_calls"] for x in rows),"gold_equal_responses":sum(x["gold_tool_result_equal"] for x in rows),
        "gold_errors_each":sum(x["gold_tool_error_native"] for x in rows),
        "normal_gold_both_pass":sum(x["scoring_pair_native_inspect"]["gold"]==[1,1] for x in rows),
        "cap_native0_inspect1":sum(x["scoring_pair_native_inspect"]["cap"]==[0,1] for x in rows),
        "noop_both_fail":sum(x["scoring_pair_native_inspect"]["noop"]==[0,0] for x in rows),
        "noop_both_pass":sum(x["scoring_pair_native_inspect"]["noop"]==[1,1] for x in rows),
        "new_model_api_calls":0, "natural_fixed_scorer_disagreements":sum(x["original_traces"]["score_disagreements"] for x in rows)}
    write("audit.json",{"schema_version":1,"totals":totals,"default_boundary":boundary,"natural_stats":natural["stats"],"tasks":rows})
    files=sorted(p for p in ROOT.iterdir() if p.is_file() and p.name not in {"fingerprints.json","pilot.json"})
    write("fingerprints.json",{p.name:sha(p) for p in files})
    print(totals)

if __name__=="__main__":
    summarize()
