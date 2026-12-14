"""Final read-only result checks plus a project-local delivery manifest. No inference."""
import sys,json,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from PIL import Image
from routing_inertia.common import ROOT,load,dump
from routing_inertia.phase2.core import P2,REPORT,digest
from routing_inertia.phase2.audit import lines

runs=[('exp7','main_v1'),('exp7','atomic_identity_v1'),('exp7','unbounded_v1'),('exp8','main_v1'),('exp9','main_v1'),('exp10','formal_v1'),('exp10','repetition_v2'),('exp10','identity_v1'),('exp10','budget_sensitivity_v1'),('exp11','state_v1')]; inventory=[]
for exp,name in runs:
    out=P2/exp/name; m=load(out/'metrics.json'); assert m['status']=='completed'
    for file in ['per_sample_results.parquet','summary.csv','metrics.json','bootstrap_ci.csv','run_config.json','execution.log']: assert (out/file).exists(),(out,file)
    f=pd.read_parquet(out/'per_sample_results.parquet'); inventory.append(dict(experiment=exp,run=name,rows=len(f),tasks=f.task_id.nunique(),samples=f[['task_id','step_id']].drop_duplicates().shape[0],per_sample_sha256=digest(out/'per_sample_results.parquet')))
state=P2/'exp11/state_v1'; f=pd.read_parquet(state/'per_sample_results.parquet')
for k in [1,3,5]: assert (f[f'pipeline_hit@{k}']==f[f'hit@{k}']*f.extraction_valid.astype(int)).all()
source={}; histories={}
for r in lines(state/'extractions.jsonl'):
    u=json.loads(r['payload']['messages'][1]['content']); assert set(u)=={'original_user_task','completed_history_data'}; source.setdefault((r['task_id'],r['step_id']),set()).add(r['source_hash'])
assert all(len(v)==1 for v in source.values()) and len(source)==30
for r in lines(state/'llm_router_outputs.jsonl'):
    if r['condition'] in ['M5s','M6']:
        histories[(r['task_id'],r['step_id'],r['condition'])]=json.loads(r['payload']['messages'][1]['content'])['completed_history_data']
for tid,step in source: assert histories[(tid,step,'M6')].startswith(histories[(tid,step,'M5s')])
cases=list((REPORT/'cases').glob('case_*.json')); state_cases=list((REPORT/'state_cases').glob('state_*.json')); assert len(cases)>=20 and len(state_cases)==30
for p in cases:
    r=load(p); assert len(r['completed_history_prefix'])==r['step_id']; assert isinstance(r['retrieval_results'][0]['ranking'],list)
for p in state_cases: assert isinstance(load(p)['router_results'],list)
pngs=list((ROOT/'plots/phase2').rglob('*.png'))
for p in pngs:
    with Image.open(p) as im: im.verify()
    q=p.with_suffix('.pdf'); assert q.exists() and q.read_bytes().startswith(b'%PDF-')
old=load(ROOT/'data/metadata/phase2/phase1_frozen_inventory.json'); changed=[]
for r in old:
    p=ROOT/r['path']
    if not p.exists() or (r.get('sha256') and digest(p)!=r['sha256']): changed.append(r['path'])
    elif not r.get('sha256') and (p.stat().st_size!=r['size'] or p.stat().st_mtime_ns!=r['mtime_ns']): changed.append(r['path'])
assert not changed
v=load(REPORT/'validation/result_checks.json'); assert all(r['exit_code']==0 for r in v['tests']); formal=next(r for r in v['llm'] if r['run']=='formal_v1'); assert formal['exact_completed_prefix_and_menu_verified']==4800 and formal['metric_mismatches']==0
hashes={str(p.relative_to(ROOT)):digest(p) for p in (ROOT/'routing_inertia/phase2').glob('*.py')}; hashes.update({str(p.relative_to(ROOT)):digest(p) for p in ROOT.glob('configs/phase2*.json')}); hashes.update({str(p.relative_to(ROOT)):digest(p) for p in (ROOT/'scripts').glob('phase2*.py')}); hashes['run_phase2.py']=digest(ROOT/'run_phase2.py'); hashes['requirements-phase2-lock.txt']=digest(ROOT/'requirements-phase2-lock.txt')
dump(REPORT/'final_source_config_hashes.json',hashes); dump(REPORT/'DELIVERY_MANIFEST.json',dict(status='complete_for_authorized_core_and_conditional_state_pilot',runs=inventory,phase1_files_checked=len(old),phase1_changes=changed,router_cases=len(cases),state_cases=len(state_cases),png_pdf_figure_pairs=len(pngs),model_server_stopped=load(ROOT/'.cache/phase2/server_stopped.json'),formal_prompt_prefixes_and_menus_verified=4800,tests=v['tests'],not_executed='Exp12 actual Agent execution: feasibility investigation and isolated followup plan only',constraint_deviation='Known early pytest synthetic fixture outside workspace; see TEST_TEMP_DEVIATION.md',evidence_scope='Internal reference matching/rank diagnostics, not Agent task errors or authorization violations'))
print('Final artifact checks passed:',len(inventory),'runs;',len(cases),'routing cases; 30 state cases;',len(pngs),'PNG/PDF pairs; Phase I unchanged.')
