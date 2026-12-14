"""Freeze an explicit compatible controller condition after a wire-format diagnosis."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
text=(root/'scripts/phase3_remote_agent8b.py').read_text(encoding='utf8')
text=text.replace('import argparse\n','import argparse\nfrom phase3_argument_protocol import decode_arguments\n',1)
old="tool=action.get('tool');args=action.get('arguments');lookup={x['name']:x for x in chosen}"
new="tool=action.get('tool');args,argument_protocol=decode_arguments(action.get('arguments'));append(folder/'argument_protocol.jsonl',dict(turn=turn,protocol=argument_protocol));lookup={x['name']:x for x in chosen}"
assert text.count(old)==1
text=text.replace(old,new)
(root/'scripts/phase3_remote_agent8b_v2.py').write_text(text,encoding='utf8')
cfg=json.loads((root/'configs/phase3_agent8b_pilot.json').read_text())
cfg['controller_protocol']='v2: accept an object or exactly one valid JSON-object string layer; do not rewrite keys, values, paths, or nested content'
(root/'configs/phase3_agent8b_v2_pilot.json').write_text(json.dumps(cfg,indent=2))
smoke=dict(cfg,task_names=['uppercase'],conditions=['all_tools'])
(root/'configs/phase3_agent8b_v2_smoke.json').write_text(json.dumps(smoke,indent=2))
protocol=dict(reason='8B v1 smoke:43/45 parameter values were strings, despite valid outer JSON.Only2callsdispatched.',
    change='Explicit new controller condition; exact one-layer JSON-object decoding before existing guards; raw v1 outputs untouched',
    unchanged='Tasks,prompts,menus,model parameters,router,budgets,verifiers,initial-state restoration',
    decision='Run the preselected10tasks x5conditions in v2 irrespective of differential outcome; no retrospective v1 success repair')
(root/'reports/phase3/EXECUTOR8B_V2_PROTOCOL_BEFORE_RUN.json').write_text(json.dumps(protocol,indent=2))
synthetic=(root/'scripts/phase3_two_server_integration.py').read_text(encoding='utf8')
synthetic=synthetic.replace('from agent import','from agent8b_v2 import').replace('import asyncio\n','import asyncio\nfrom phase3_argument_protocol import decode_arguments\n',1)
synthetic=synthetic.replace('synthetic_two_server_v1','synthetic_two_server_8b_v2').replace('Qwen3-1.7B-Q8_0.gguf','Qwen/Qwen3-8B').replace('Qwen3-1.7B Q8_0','Qwen3-8B FP16')
synthetic=synthetic.replace("args=action.get('arguments');tool=tools.get(name)","args,argument_protocol=decode_arguments(action.get('arguments'));tool=tools.get(name)")
synthetic=synthetic.replace("response=post('/v1/chat/completions',payload);append", "\n                try:response=post('/v1/chat/completions',payload)\n                except Exception as exc:errors.append(repr(exc));stop='model_endpoint_error';break\n                append")
(root/'scripts/phase3_two_server_integration8b_v2.py').write_text(synthetic,encoding='utf8')
