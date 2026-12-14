"""Replay the frozen official native transcripts offline against both fixed-version scorers."""
import asyncio
from collections import Counter
import json
import tempfile
from runtime import ROOT, save_json
from replay import parsed, sha
from inspect_ai.model import ChatMessageAssistant,ChatMessageUser,ModelName
from inspect_ai.scorer import Target
from inspect_ai.solver import TaskState
from inspect_ai.tool import ToolDef,ToolError
from inspect_ai.util import Store
from inspect_ai.util._store import init_subtask_store
from inspect_evals.tau2 import tau2_retail
from inspect_evals.tau2.retail.scorer import retail_scorer
from inspect_evals.tau2.retail.tools import all_retail_tools,get_retail_tools
from tau2.data_model.simulation import SimulationRun
from tau2.data_model.tasks import Task
from tau2.domains.retail.environment import get_tasks,get_environment
from tau2.evaluator.evaluator import evaluate_simulation,EvaluationType
from tau2.user.user_simulator import get_global_user_sim_guidelines

def norm_error(x):
    val=parsed(x)
    return str(val).removeprefix("Error: ").strip()

async def main():
    frozen=json.loads((ROOT/"natural_freeze.json").read_bytes())
    ids={s.split("/")[-1] for s in frozen["study_ids"]}
    archive=json.loads((ROOT/"cache/natural_run.json").read_bytes())
    tasks={t.id:t for t in get_tasks("test")}
    samples={str(s.id):s for s in tau2_retail(shuffle=False).dataset}
    old_tasks={t["id"]:Task.model_validate(t) for t in archive["tasks"] if t["id"] in ids}
    info=archive["info"]
    env_fixture=get_environment()
    identity={"task_canonical_data_equal":{i:tasks[i].model_dump()==old_tasks[i].model_dump() for i in sorted(ids)},
        "archive_git_commit":info["git_commit"],"archived_in_commit":frozen["commit"],
        "archive_policy_matches":info["environment_info"]["policy"].split()==env_fixture.get_policy().split(),
        "archive_sim_guidelines_match":info["user_info"]["global_simulation_guidelines"].split()==get_global_user_sim_guidelines().split(),
        "production_tool_schema_available":bool(info["environment_info"].get("tool_defs")),
        "production_initial_db_hash_available":bool(info["environment_info"].get("db_hash")),
        "production_code_status":"GitHub tree API returned HTTP 422 for the self-reported production SHA. Per-path recorded tool returns and current scorers can still be checked.",
        "historical_exact_version_verdict":"H", "role_implementations":[info["agent_info"]["implementation"],info["user_info"]["implementation"]],
        "models":[info["agent_info"]["llm"], info["user_info"]["llm"]],"max_steps":info["max_steps"]}
    menu={ToolDef(v).name:v for v in (factory() for factory in all_retail_tools)}
    out=[]
    with tempfile.TemporaryDirectory(prefix="if2_natural_") as temp:
        tempfile.tempdir=temp
        for rec in archive["simulations"]:
            i=rec["task_id"]
            if i not in ids: continue
            sim=SimulationRun.model_validate(rec)
            t=tasks[i]
            mapped=samples[i]
            row={"task_id":i,"trial":sim.trial,"simulation_id":sim.id,"termination":sim.termination_reason.value,"published_score":sim.reward_info.reward,
                "archive_task_equal":identity["task_canonical_data_equal"][i],"published_transcript_sha256":sha(rec["messages"]),"errors":[]}
            # Native EnvironmentEvaluator independently requires every replayed tool
            # result to equal its recorded native response in Environment.set_state.
            try:
                reward=evaluate_simulation(sim,t,EvaluationType.ALL,False,"retail")
                row["native_current_score"]=reward.reward
            except Exception as exc:
                row["native_current_score"]=None
                row["errors"].append("native:"+type(exc).__name__)
            init_subtask_store(Store())
            by_call={m.id:m for m in sim.messages if m.role=="tool"}
            messages=list(mapped.input)
            matches=Counter(); n=0; first=True
            try:
                for m in sim.messages:
                    if m.role=="tool": continue
                    if first:
                        assert m.role=="assistant" and not m.tool_calls
                        first=False
                        continue  # native fixed scaffold greeting; host has its own fixed bootstrap
                    if m.role=="assistant" and m.tool_calls:
                        for call in m.tool_calls:
                            observed=by_call[call.id]; n+=1
                            try:
                                text=await menu[call.name](**call.arguments); err=False
                            except ToolError as e:
                                text=str(e);err=True
                            if err and observed.error:
                                equal=norm_error(text)==norm_error(observed.content)
                            else:
                                equal=(err==observed.error and (parsed(text)==parsed(observed.content) or parsed(text)==observed.content or parsed(observed.content)==text))
                            matches["match" if equal else "mismatch"]+=1
                    elif m.role=="assistant" and m.content is not None:
                        messages.append(ChatMessageUser(content=m.content))
                    elif m.role=="user" and m.content is not None:
                        messages.append(ChatMessageAssistant(content=m.content))
                state=TaskState(model=ModelName("mockllm/replay"),sample_id=i,epoch=1,input=mapped.input,messages=messages,metadata=mapped.metadata)
                result=await retail_scorer()(state,Target(mapped.target))
                row["inspect_current_score"]=int(result.value=="C")
                row["inspect_final_db"]=sha(get_retail_tools().db.model_dump(mode="json"))
            except Exception as exc:
                row["inspect_current_score"]=None
                row["errors"].append("inspect:"+type(exc).__name__)
            row["recorded_tool_calls"]=len(by_call)
            row["replayed_tool_calls"]=n
            row["host_observations_match_after_serialization"]=matches["match"]
            row["host_observations_differ"]=matches["mismatch"]
            out.append(row)
            if len(out)%8==0: print("checked",len(out),flush=True)
        tempfile.tempdir=None
    stats={"eligible_archive_trajectories":len(archive["simulations"]),"matched":len(out),
        "natural_termination_counts":dict(Counter(r["termination"] for r in out)),
        "native_published_current_equal":sum(r["published_score"]==r["native_current_score"] for r in out),
        "current_score_pairs":dict(Counter(f'{r["native_current_score"]}/{r["inspect_current_score"]}' for r in out)),
        "source_score_population":dict(Counter(r["published_score"] for r in out)),
        "tool_calls":sum(r["recorded_tool_calls"] for r in out),"host_matches":sum(r["host_observations_match_after_serialization"] for r in out),
        "records_with_errors":sum(bool(r["errors"]) for r in out)}
    save_json(ROOT/"natural_replay.json",{"identity":identity,"stats":stats,"rows":out})
    print(stats)

if __name__=="__main__":
    asyncio.run(main())
