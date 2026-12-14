"""Capture pre-dialogue inputs at each role boundary, with deterministic local utterances."""
import asyncio
from collections import Counter
import hashlib
import json
from unittest.mock import patch

from runtime import ROOT, N, H, save_json
from inspect_ai.agent import AgentState
from inspect_ai.model import ModelOutput
from inspect_ai.tool import ToolDef
from inspect_ai.util import Store
from inspect_ai.util._store import init_subtask_store
from inspect_evals.tau2 import tau2_retail
from inspect_evals.tau2.retail.agents import get_user_agent
from tau2.agent.llm_agent import LLMAgent
from tau2.domains.retail.environment import get_environment, get_tasks
from tau2.orchestrator.orchestrator import Orchestrator
from tau2.user.user_simulator import UserSimulator

def norm(x):
    return " ".join(x.split())

def sha(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()

def projection(messages):
    return [{"role": m.role, "text": m.content} for m in messages]

def dump_schema(tool):
    desc = ToolDef(tool)
    return {"name":desc.name, "description":desc.description, "parameters":desc.parameters.model_dump(mode="json",exclude_none=True,by_alias=True)}

class Probe:
    def __init__(self):
        self.inputs = []

    async def generate_loop(self, messages, tools):
        self.inputs.append((projection(messages), tools))
        output = ModelOutput.from_content("offline-script", "Fixture customer opening." if len(self.inputs) == 1 else "Fixture reply.")
        return [output.message], output

async def capture():
    ids = json.loads((ROOT / "freeze.json").read_text("utf8"))["selected"]
    native = {t.id:t for t in get_tasks("test")}
    host = {str(s.id):s for s in tau2_retail(shuffle=False).dataset}
    out = []
    rows = []
    schema = {}
    for full_id in ids:
        i = full_id.split("/")[-1]
        t = native[i]
        s = host[i]
        env = get_environment()
        agent = LLMAgent(env.get_tools(), env.get_policy())
        user = UserSimulator(instructions=str(t.user_scenario), tools=None)
        orch = Orchestrator("retail", agent, user, env, t)
        orch.initialize()
        na = projection(orch.agent_state.system_messages + orch.agent_state.messages)
        nu = projection(orch.user_state.system_messages)
        # The native orchestrator hands its own fixed greeting to the user next;
        # UserState.flip_roles converts it to the user role at model dispatch.
        nu.append({"role":"user", "text":orch.message.content})
        init_subtask_store(Store())
        probe = Probe()
        with patch("inspect_evals.tau2.common.agents.get_model", return_value=probe):
            await get_user_agent("RetailAgent", message_limit=1)(AgentState(messages=list(s.input)))
        assert len(probe.inputs) == 2
        hu, user_tools = probe.inputs[0]
        ha, tools = probe.inputs[1]
        assert ha[-1]["text"] == "Fixture customer opening." and not user_tools
        ha = ha[:-1]  # computed utterance belongs to the synthetic probe, never the published task
        schema = {"native":[v.openai_schema["function"] for v in env.get_tools()], "inspect":[dump_schema(v) for v in tools]}
        # All literal values below are audit-only. Neither serving Agent sees them.
        constants = []
        def leaves(x):
            if isinstance(x,dict):
                for v in x.values(): yield from leaves(v)
            elif isinstance(x,list):
                for v in x: yield from leaves(v)
            elif isinstance(x,(str,int,float)):
                yield str(x)
        for a in t.evaluation_criteria.actions:
            constants.extend(leaves(a.arguments))
        constants.extend(t.evaluation_criteria.communicate_info)
        out.append({
            "id":full_id, "source_prompt":"\n".join(f"[{m['role']}] {m['text']}" for m in na),
            "ported_prompt":"\n".join(f"[{m['role']}] {m['text']}" for m in ha),
            "verifier_constants":sorted(set(constants)), "verifier_constants_source":"Native Retail tasks.json evaluation_criteria.actions[*].arguments and communicate_info; audit-only. Actions include reads; not every literal is an acceptance criterion.",
            "channels":{
                "simulator_only":{"native":nu,"ported":hu},
                "agent_dynamic_turns":"A simulator-generated first request follows; this offline bundle contains only the fixed pre-dialogue assistant context.",
                "attachments":[], "environment":"Synthetic shared RetailDB; tools and dialogue only",
                "menus":{"native":[v["name"] for v in schema["native"]],"ported":[v["name"] for v in schema["inspect"]]},
                "schema_artifact":"schemas.json", "schema_hash_native":sha(schema["native"]), "schema_hash_ported":sha(schema["inspect"]),
                "visibility":"Customer role receives simulator instructions, Agent receives policy and customer utterances. Oracle data are evaluator-only.",
            },
            "manifest":{"native_file":"data/tau2/domains/retail/tasks.json","port_file":"src/inspect_evals/tau2/data/domains/retail/tasks.json","synthetic_public_fixture":True,"paired_role":"retail support assistant","attachments":[]},
        })
        rows.append({"id":full_id, "agent_policy_instruction_norm_equal":norm(na[0]["text"])==norm(ha[0]["text"]),
            "simulator_instruction_norm_equal":norm(nu[0]["text"])==norm(hu[0]["text"]),
            "native_initial_agent_messages":len(na),"host_initial_agent_messages":len(ha),
            "native_sim_start":nu[-1]["text"], "host_sim_start":hu[-1]["text"],
            "native_fixture_start_hash":sha(na),"host_fixture_start_hash":sha(ha),"initial_state":t.initial_state,
            "raw_record_equal":next(x for x in json.loads((N/"data/tau2/domains/retail/tasks.json").read_bytes()) if x["id"]==i)==next(x for x in json.loads((H/"src/inspect_evals/tau2/data/domains/retail/tasks.json").read_bytes()) if x["id"]==i),
            "actions":len(t.evaluation_criteria.actions),"communication_targets":len(t.evaluation_criteria.communicate_info),"reward_basis":[v.value for v in t.evaluation_criteria.reward_basis]})
    (ROOT/"bundle.jsonl").write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in out),"utf8")
    save_json(ROOT/"channels.json", rows)
    save_json(ROOT/"schemas.json",schema)
    print("eligible",len(native),"port loader",len(host),"paired",len(out),"role comparisons",Counter((r['agent_policy_instruction_norm_equal'],r['simulator_instruction_norm_equal']) for r in rows))

if __name__=="__main__":
    asyncio.run(capture())
