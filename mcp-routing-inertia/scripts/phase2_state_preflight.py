"""Model-free verification of the fixed real state panel before any extraction."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from routing_inertia.common import ROOT,load,dump
from routing_inertia.phase2.core import P2,key,dataset,digest
from routing_inertia.phase2.history import Tokens,components,render
from routing_inertia.phase2.atomic_identity import atomic_value
from routing_inertia.phase2.state import extraction_payload
from routing_inertia.phase2.llm import MODEL_DIR,rendered_prompt

cfg=load(ROOT/'configs/phase2_state.json'); tasks,schemas,_=dataset(dict(cfg,task_limit=None)); panel=load(P2/'exp10/formal_v1/selected_samples.json'); tok=Tokens(MODEL_DIR/'qwen_tokenizer.json'); samples=sum([sorted([s for s in panel if s['group']==group],key=lambda s:key(s['task_id'],'state-panel'))[:n] for group,n in [('repeat',cfg['state']['repeat']),('switch',cfg['state']['switch'])]],[]); rows=[]
for s in samples:
    t=tasks[s['task_id']]; history=t['batches'][:s['step_id']]; source,_=components(history,cfg['state']['source_budgets'],tok,structured=True); source['I'],_=atomic_value(history,cfg['state']['source_budgets']['I'],tok); source_text=render('',source,'F111').strip()
    for field,text in source.items():
        assert tok.n(text)<=cfg['state']['source_budgets'][field]
        for line in text.splitlines():
            r=json.loads(line); assert 0<=r['step']<s['step_id']
            if field=='I': assert r['value'] in schemas
    raw,_=components(history,cfg['state']['routing_budgets'],tok,structured=True); raw['I'],_=atomic_value(history,cfg['state']['routing_budgets']['I'],tok); structured_text=render('',raw,'F111').strip(); assert tok.n(structured_text)<=cfg['state']['routing_history_tokens']
    sizes={kind:tok.n(rendered_prompt(extraction_payload(t['user_query'],source_text,kind,cfg))) for kind in ['summary','state']}; assert max(sizes.values())+cfg['state']['extraction_output_tokens']<=cfg['llm']['context_length']
    rows.append(dict(task_id=s['task_id'],step_id=s['step_id'],group=s['group'],source_hash=key(source_text),extract_prompt_tokens=sizes,structured_raw_route_tokens=tok.n(structured_text)))
dump(ROOT/'reports/phase2/audits/state_preflight.json',dict(samples=rows,source_sha256=digest(ROOT/'routing_inertia/phase2/state.py'),all_checks_passed=True,inference_calls=0)); print('State real-panel source/JSON/budget preflight passed:',len(rows))
