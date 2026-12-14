"""Find minimum sets of declared observations sufficient for a finite output decision."""
from collections import defaultdict
from itertools import combinations
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
BASE=HERE.parent


def sufficient(worlds, channels):
    blocks=defaultdict(list)
    for world in worlds:
        signature=tuple(world["channels"][name] for name in channels)
        blocks[signature].append(world)
    failures=[]
    for members in blocks.values():
        shared=set.intersection(*(set(w["accepts"]) for w in members))
        if not shared:
            failures.append([w["name"] for w in members])
    return failures


def decision(worlds):
    names=sorted(worlds[0]["channels"])
    minimal=[]
    for size in range(len(names)+1):
        for subset in combinations(names,size):
            if any(set(x).issubset(subset) for x in minimal):
                continue
            if not sufficient(worlds,subset):
                minimal.append(list(subset))
    return {"minimal_sufficient_subsets":minimal,"indistinguishable_with_all":sufficient(worlds,names)}


def main():
    prior=json.loads((BASE.parent/"EXPERIMENTS/port_transfer/migration_witness.json").read_bytes())
    pair=prior["constructed_pair"]
    hashes=pair["target_set_hashes"]
    scores=pair["acceptance_matrix_rows_worlds_cols_outputs"]
    assert len(set(hashes))==2 and scores==[[1,0],[0,1]]
    def migration(key):
        return [dict(name=f"world{i}",channels={"initial":p,"template":"fixed-chinook-template"},
                     accepts=[h for h,passed in zip(hashes,scores[i]) if passed]) for i,p in enumerate(pair[key])]
    orders=json.loads((BASE/"agent_runs/offline.json").read_bytes())["order_comparison"]
    worlds=sorted({r["world"] for r in orders})
    def order(conditions):
        return [dict(name=w,channels={k:(w if varies else "fixed") for k,varies in conditions.items()},
                     accepts=[r["copy_answer_from"] for r in orders if r["world"]==w and r["accepted"]]) for w in worlds]
    cases={"migration_original":migration("expanded_input_hashes"),"migration_port":migration("projected_payload_hashes"),
           "order_neutral":order({"prompt":False,"lookup_order":True}),
           "order_synchronized_note":order({"prompt":True,"lookup_order":True})}
    # A task may have multiple legal outputs; worlds may overlap without being identical.
    control=[dict(name="w0",channels={"record":"a"},accepts=["either","first"]),
             dict(name="w1",channels={"record":"b"},accepts=["either","second"])]
    cases["constructed_shared_valid_output_control"]=control
    out={k:{"worlds":v,**decision(v)} for k,v in cases.items()}
    assert out["migration_port"]["indistinguishable_with_all"]==[["world0","world1"]]
    assert out["order_neutral"]["minimal_sufficient_subsets"]==[["lookup_order"]]
    assert out["constructed_shared_valid_output_control"]["minimal_sufficient_subsets"]==[[]]
    (HERE/"witnesses.json").write_text(json.dumps(out,indent=2),encoding="utf-8")
    print({k:v["minimal_sufficient_subsets"] for k,v in out.items()})


if __name__=="__main__":
    main()
