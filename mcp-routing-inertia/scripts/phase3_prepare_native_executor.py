"""Freeze exactly one additional native protocol condition, not prompt search."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
source=(root/'scripts/phase3_remote_executor_server.py').read_text(encoding='utf8')
source=source.replace('default=18769','default=18770').replace('qwen8b_executor_v1','qwen8b_native_executor_v3')
source=source.replace("enable_thinking=False)","enable_thinking=False,tools=payload.get('tools'))")
old="result=dict(tokens=tokenizer.encode(payload['content'],add_special_tokens=payload.get('add_special',False)))"
new="content=tokenizer.apply_chat_template(payload['messages'],tools=payload.get('tools'),tokenize=False,add_generation_prompt=True,enable_thinking=False) if 'messages' in payload else payload['content']; result=dict(tokens=tokenizer.encode(content,add_special_tokens=payload.get('add_special',False)))"
assert old in source;source=source.replace(old,new)
source=source.replace('Native unconstrained JSON instructed by unchanged controller prompt; response_format is logged, not a grammar guarantee','Native Qwen tools chat template; tool-call tags parsed strictly by the controller; raw generation preserved')
(root/'scripts/phase3_remote_native_executor_server.py').write_text(source,encoding='utf8')
cfg=json.loads((root/'configs/phase3_agent8b_v2_pilot.json').read_text())
cfg.update(controller_protocol='v3: native Qwen tools template; assistant tool_calls and tool-role actual text results; oneJSONobjectstringargumentlayer; no prompt tuning',observation_chars=1800,virtual_retrieval_tool=True)
cfg['executor_model']['endpoint']='DGX loopback-only18770';cfg['executor_model']['note']='Native Qwen tool-calling protocol, separate condition; model weights/parameters unchanged'
(root/'configs/phase3_agent_native_v3_pilot.json').write_text(json.dumps(cfg,indent=2))
(root/'configs/phase3_agent_native_v3_smoke.json').write_text(json.dumps(dict(cfg,task_names=['uppercase'],conditions=['all_tools']),indent=2))
(root/'reports/phase3/NATIVE_EXECUTOR_V3_PROTOCOL_BEFORE_RUN.json').write_text(json.dumps(dict(
    reason='Both existing protocols reached all-zero AllTools floor; native model tools/role format is an engineering capability check',
    changes=['native structured function schemas','assistant/tool role history instead of nested JSON observation envelopes','model-visible schemas contain qualifiedname/description/parameters only','virtual retrieval function, present in every condition'],
    fixed='Same preselected10tasks,sourceZIPs,verifiers,modelweights,FP16,temperature0,seed0,K5businessTools+1controllertool,max30calls45turns3reretrievals1024output8192context',
    safety='Actual calls remain path-guarded in fixture copies; no external services, arbitrary code, credentials or reference labels',
    stop_rule='Exactly this one extra native-protocol version. Keep prior failures; runall5conditions irrespective of differential outcome; no further prompt variants to obtain positive results',
    caveat='Native history format is a new executor condition, not claimed semantically identical to v1/v2 or a model-size-only test'),indent=2))
