"""Default-budget witness with identical task-relevant turns; no fixture mutations or tools."""
import asyncio
import json
from unittest.mock import patch
from runtime import ROOT, save_json
from replay import *
from tau2.config import DEFAULT_MAX_STEPS
from tau2.data_model.simulation import TerminationReason
from inspect_evals.tau2.common.agents import DEFAULT_MESSAGE_LIMIT

async def main():
    ids = [s.split("/")[-1] for s in json.loads((ROOT/"freeze.json").read_bytes())["selected"]]
    native_tasks = {t.id:t for t in get_tasks("test")}
    env = get_environment()
    # First frozen item whose gold actions do not write to the database.
    t = next(native_tasks[i] for i in ids if all(env.tools.tool_type(a.name).value=="read" for a in native_tasks[i].evaluation_criteria.actions))
    s = next(s for s in tau2_retail(shuffle=False).dataset if str(s.id)==t.id)
    user_text = "Fixture customer continues."
    agent_text = terminal_reply(t)
    sim_agent = LLMAgent(env.get_tools(),env.get_policy())
    sim_user = UserSimulator(instructions=str(t.user_scenario))
    native_counts = {"user":0,"agent":0}
    def native_emit(role,text):
        def emit(**kw):
            native_counts[role]+=1
            return AssistantMessage(role="assistant",content=text)
        return emit
    orch=Orchestrator("retail",sim_agent,sim_user,env,t,max_steps=DEFAULT_MAX_STEPS)
    with patch("tau2.agent.llm_agent.generate",native_emit("agent",agent_text)), patch("tau2.user.user_simulator.generate",native_emit("user",user_text)):
        sim=orch.run()
    stopped = evaluate_simulation(sim,t,EvaluationType.ALL,False,"retail").reward
    changed_flag = evaluate_simulation(sim.model_copy(update={"termination_reason":TerminationReason.USER_STOP}),t,EvaluationType.ALL,False,"retail").reward
    init_subtask_store(Store())
    host_counts={"user":0,"agent":0}
    def host_emit(role,text):
        def emit(*args):
            host_counts[role]+=1
            o=ModelOutput.from_content("mockllm/"+role,text)
            o.usage=ModelUsage(input_tokens=0,output_tokens=0,total_tokens=0)
            return o
        return emit
    models={k:get_model("mockllm/"+k,custom_outputs=host_emit(k,v),memoize=False) for k,v in [("user",user_text),("agent",agent_text)]}
    with patch("inspect_evals.tau2.common.agents.get_model",side_effect=lambda *args,**kw:models["user" if kw.get("role")=="user" else "agent"]):
        state=await get_user_agent("RetailAgent")(AgentState(messages=list(s.input)))
    task_state=TaskState(model=ModelName("mockllm/agent"),sample_id=s.id,epoch=1,input=s.input,messages=state.messages,metadata=s.metadata)
    port_score=await retail_scorer()(task_state,Target(s.target))
    n_turns=[(m.role,m.content) for m in sim.messages][1:]  # initial greeting is a fixed scaffold artifact
    h_turns=[("user" if m.role=="assistant" else "assistant",m.text) for m in state.messages[len(s.input):]]
    assert n_turns == h_turns and native_counts == host_counts
    assert stopped==0 and changed_flag==1 and port_score.value=="C"
    result={"id":t.id,"fixture":"first frozen read-only task in ranking; evaluator-privileged deterministic agent returns the required communication and the customer keeps communicating without emitting a stop token",
        "inference_requests":0,"actual_tool_calls":0,"native_budget":DEFAULT_MAX_STEPS,"inspect_default_outer_rounds":DEFAULT_MESSAGE_LIMIT,
        "identical_post_bootstrap_role_and_text_sequence":n_turns==h_turns,"turns":len(n_turns),"turn_digest":sha(n_turns),
        "native_actual_turns":native_counts,"inspect_actual_turns":host_counts,"native_reason":sim.termination_reason.value,
        "native_score":stopped,"inspect_score":int(port_score.value=="C"),"native_score_if_only_reason_flag_changed":changed_flag,
        "db_equal":sha(env.tools.db.model_dump(mode="json"))==sha(get_retail_tools().db.model_dump(mode="json")),
        "generalization":"This is a constructed witness on a published task, not an observed frequency in genuine agent sessions."}
    save_json(ROOT/"default_boundary.json",result)
    print(t.id,len(n_turns),stopped,port_score.value,changed_flag)

if __name__=="__main__":
    asyncio.run(main())
