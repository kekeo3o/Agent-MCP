"""Freeze a distinct 8B executor condition; keep prior 1.7B pilot immutable."""
import hashlib
import json
from pathlib import Path

root=Path(__file__).resolve().parents[1]
source=root/'scripts/phase3_remote_agent.py';text=source.read_text(encoding='utf8')
text=text.replace('http://127.0.0.1:18768','http://127.0.0.1:18769').replace("model='Qwen3-1.7B-Q8_0.gguf'","model='Qwen/Qwen3-8B'")
(root/'scripts/phase3_remote_agent8b.py').write_text(text,encoding='utf8')
cfg=json.loads((root/'configs/phase3_agent_pilot.json').read_text())
cfg['executor_model']=dict(model='Qwen/Qwen3-8B',runtime='Transformers4.51.3 PyTorch2.6.0 FP16 DGX GPU0',endpoint='DGX loopback-only port18769',
    note='New fixed executor/backend condition; native generation is JSON-instructed but not constrained by llama.cpp response_format grammar')
cfg['scope']='10 official isolated single-server public tasks x5routerconditions; not cross-server validation; no safety claim'
(root/'configs/phase3_agent8b_pilot.json').write_text(json.dumps(cfg,indent=2))
smoke=dict(cfg,task_names=['uppercase'],conditions=['all_tools'])
(root/'configs/phase3_agent8b_smoke.json').write_text(json.dumps(smoke,indent=2))
protocol=dict(original_controller_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),changes=['executor endpoint','executor model name','executor/backend metadata'],
    unchanged='SYSTEM prompt, BM25 router, exact task/schema, observation serialization, budgets, verifier, per-trial restoration',
    output_protocol='Native Transformers generation, fixed JSON instruction; invalid outputs count explicitly; not a model-size-only comparison',
    rule='Smoke is separate; do not tune prompts on its outcome. Keep all5conditions identical within10taskpilot.')
(root/'reports/phase3/EXECUTOR8B_PROTOCOL_BEFORE_RUN.json').write_text(json.dumps(protocol,indent=2))
