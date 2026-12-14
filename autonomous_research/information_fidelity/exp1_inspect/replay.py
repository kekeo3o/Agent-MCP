"""Run golden fixture actions on both public simulators and score local scripted transcripts."""
import argparse
import asyncio
import json
import tempfile
from unittest.mock import patch
from runtime import ROOT, save_json
from bundle import sha
from inspect_ai.agent import AgentState
from inspect_ai.model import ModelOutput, ModelName, ModelUsage, get_model
from inspect_ai.model._openai import openai_chat_message
from inspect_ai.scorer import Target
from inspect_ai.solver import TaskState
from inspect_ai.util import Store, store_as
from inspect_ai.util._store import init_subtask_store
from inspect_evals.tau2 import tau2_retail
from inspect_evals.tau2.common.agents import StoredAgentState
from inspect_evals.tau2.retail.agents import get_user_agent
from inspect_evals.tau2.retail.scorer import retail_scorer
from inspect_evals.tau2.retail.tools import get_retail_tools
from tau2.agent.llm_agent import LLMAgent
from tau2.domains.retail.environment import get_environment, get_tasks
from tau2.data_model.message import AssistantMessage, ToolCall
from tau2.evaluator.evaluator import evaluate_simulation, EvaluationType
from tau2.orchestrator.orchestrator import Orchestrator
from tau2.user.user_simulator import UserSimulator


def terminal_reply(t):
    return "Fixture result. " + " ".join(t.evaluation_criteria.communicate_info)


def parsed(text):
    # An unquoted ID or a number can get an extra JSON string layer on the native side.
    try:
        val = json.loads(text)
    except (ValueError, TypeError):
        return text
    return val


def native(t, mode):
    acts = [] if mode == "noop" else t.evaluation_criteria.actions
    n = len(acts)
    opened = True
    pos = 0
    def user_generate(**kw):
        nonlocal opened
        text = "Fixture customer opening." if opened else "###STOP###"
        opened = False
        return AssistantMessage(role="assistant", content=text)

    def agent_generate(**kw):
        nonlocal pos
        if pos < n:
            a = acts[pos]
            pos += 1
            return AssistantMessage(role="assistant",tool_calls=[ToolCall(id=f"offline-{pos}", name=a.name,arguments=a.arguments,requestor="assistant")])
        return AssistantMessage(role="assistant",content="Fixture reply." if mode=="noop" else terminal_reply(t))

    env = get_environment()
    initial = sha(env.tools.db.model_dump(mode="json"))
    agent = LLMAgent(env.get_tools(), env.get_policy())
    user = UserSimulator(instructions=str(t.user_scenario))
    limit = 2*n+2 if mode == "cap" else 200
    orch = Orchestrator("retail", agent, user, env, t,max_steps=limit)
    with patch("tau2.agent.llm_agent.generate",side_effect=agent_generate), patch("tau2.user.user_simulator.generate",side_effect=user_generate):
        sim = orch.run()
    reward = evaluate_simulation(sim,t,EvaluationType.ALL,False,"retail")
    returns = [(m.content, m.error) for m in sim.messages if m.role=="tool"]
    return {"score":int(reward.reward),"reason":sim.termination_reason.value, "steps":orch.step_count,"limit":limit,
            "received_tool_calls":len(returns),"initial_db":initial,"final_db":sha(env.tools.db.model_dump(mode="json"))}, returns


async def host(t,s,mode):
    init_subtask_store(Store())
    acts = [] if mode=="noop" else t.evaluation_criteria.actions
    # Official Inspect mock provider; its generate_loop dispatches registered tools.
    user_outputs = [ModelOutput.from_content("mockllm/user","Fixture customer opening."),ModelOutput.from_content("mockllm/user","###STOP###")]
    agent_outputs = [ModelOutput.for_tool_call("mockllm/assistant",a.name,a.arguments,tool_call_id=f"offline-{k+1}",content="") for k,a in enumerate(acts)]
    agent_outputs.append(ModelOutput.from_content("mockllm/assistant","Fixture reply." if mode=="noop" else terminal_reply(t)))
    # Mock provider otherwise downloads a tokenizer to estimate pretend usage.
    # These are fixture outputs; no billed or inferred tokens enter our metrics.
    for response in agent_outputs + user_outputs:
        response.usage=ModelUsage(input_tokens=0,output_tokens=0,total_tokens=0)
    u = get_model("mockllm/user", custom_outputs=user_outputs, memoize=False)
    a = get_model("mockllm/assistant", custom_outputs=agent_outputs, memoize=False)
    initial = sha(get_retail_tools().db.model_dump(mode="json"))
    limit = 1 if mode=="cap" else 100
    def resolve(*args,**kw):
        return u if kw.get("role")=="user" else a
    with patch("inspect_evals.tau2.common.agents.get_model",side_effect=resolve):
        state = await get_user_agent("RetailAgent",message_limit=limit)(AgentState(messages=list(s.input)))
    stored = store_as(StoredAgentState,"RetailAgent")
    # Error details are structured on Inspect messages; the official OpenAI
    # projection restores the human-readable detail into the content field.
    returns = [((await openai_chat_message(m))["content"], m.error is not None) for m in stored.messages if m.role=="tool"]
    task_state = TaskState(model=ModelName("mockllm/assistant"),sample_id=s.id,epoch=1,input=s.input,messages=state.messages,metadata=s.metadata)
    score = await retail_scorer()(task_state,Target(s.target))
    final_input = state.messages[-1]
    stop = final_input.role == "assistant" and "###STOP###" in final_input.text
    return {"score":int(score.value=="C"),"reason":"user_stop" if stop else "outer_limit_return",
            "limit":limit,"received_tool_calls":len(returns),"initial_db":initial,
            "final_db":sha(get_retail_tools().db.model_dump(mode="json"))},returns


async def run(limit):
    ids = json.loads((ROOT/"freeze.json").read_text("utf8"))["selected"]
    tasks={t.id:t for t in get_tasks("test")}
    samples={str(s.id):s for s in tau2_retail(shuffle=False).dataset}
    all_rows=[]
    with tempfile.TemporaryDirectory(prefix="if2_retail_") as temp:
        # The vendored Inspect gzip loader allocates a temporary JSON on each call.
        # Keep these inside this private replay directory to clean them together.
        tempfile.tempdir=temp
        for full_id in ids[:limit]:
            t=tasks[full_id.split("/")[-1]]
            row={"id":full_id,"modes":{},"witness_type":"constructed scripted transcripts on unchanged published tasks"}
            for mode in ["gold","cap","noop"]:
                native_result,n_ret=native(t,mode)
                host_result,h_ret=await host(t,samples[t.id],mode)
                assert len(n_ret)==len(h_ret)==(0 if mode=="noop" else len(t.evaluation_criteria.actions)),(t.id,mode,len(n_ret),len(h_ret))
                detail=[]
                for action,(nv,ne),(hv,he) in zip(t.evaluation_criteria.actions,n_ret,h_ret):
                    pn,ph=parsed(nv),parsed(hv)
                    # Native wraps primitive string responses as JSON in some environments.
                    equal=pn==ph or pn==hv or nv==ph
                    detail.append({"name":action.name,"native_error":ne,"ported_error":he,"native_bytes":len(nv.encode()),"ported_bytes":len(hv.encode()),
                        "content_equal_one_json_layer":equal, "native_visible_sha256":sha(nv),"ported_visible_sha256":sha(hv)})
                row["modes"][mode]={"native":native_result,"inspect":host_result,"tool_responses":detail}
            all_rows.append(row)
            file="replay.json" if limit==len(ids) else "pilot.json"
            save_json(ROOT/file,all_rows)
            print(full_id,[(k,v["native"]["score"],v["inspect"]["score"],v["native"]["reason"],v["inspect"]["reason"]) for k,v in row["modes"].items()], flush=True)
        tempfile.tempdir=None


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--limit",type=int,default=18)
    asyncio.run(run(p.parse_args().limit))
