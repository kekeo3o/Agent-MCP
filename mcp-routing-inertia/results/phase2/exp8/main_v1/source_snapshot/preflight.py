import ast
import json
import pathlib
import time
import numpy as np
import pandas as pd
from ..common import ROOT,PROCESSED,load,dump
from ..metrics import inertia_metrics
from ..retrieval import INSTRUCTION
from .core import REPORT,digest,dataset,key
from .history import Tokens,components,render,FACTORS,residuals

def run(cfg):
    REPORT.mkdir(parents=True,exist_ok=True); dest=ROOT/'data/metadata/phase2'; dest.mkdir(parents=True,exist_ok=True)
    old=[]
    for directory in ['reports','configs','routing_inertia','scripts','results']:
        for p in (ROOT/directory).rglob('*'):
            if not p.is_file() or 'phase2' in p.parts or p.name.startswith('phase2_') or '__pycache__' in p.parts: continue
            item=dict(path=str(p.relative_to(ROOT)),size=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns)
            if directory in ['reports','configs'] or p.suffix=='.py' or p.name in ['metrics.json','run_config.json','per_sample_results.parquet']: item['sha256']=digest(p)
            if p.suffix=='.py': item['definitions']=[n.name for n in ast.walk(ast.parse(p.read_text(encoding='utf-8'))) if isinstance(n,(ast.FunctionDef,ast.ClassDef))]
            old.append(item)
    dump(dest/'phase1_frozen_inventory.json',old)
    tasks,schemas,samples=dataset(cfg); tok=Tokens(); audits=[]; effective=[]; equivalence={}; residual=[]
    for s in samples:
        t=tasks[s['task_id']]; history=t['batches'][:s['step_id']]
        for rep in ['R1','R3']:
            values,a=components(history,cfg['budgets'],tok,rep=='R3')
            for condition in FACTORS:
                text=render(t['user_query'],values,condition)
                audits.append(dict(task_id=s['task_id'],step_id=s['step_id'],representation=rep,condition=condition,input_hash=key(text),input_tokens=tok.n(INSTRUCTION+text,True),user_preserved=text.startswith(t['user_query']),field_hashes=json.dumps({f:key(values[f]) for b,f in zip(condition[1:],'IAO') if b=='1'})))
            for item in a: effective.append(dict(task_id=s['task_id'],step_id=s['step_id'],representation=rep,**item))
        raw={'A':'\n'.join(json.dumps(c['arguments']) for b in history for c in b['calls']),'O':'\n'.join(json.dumps(c['observation']) for b in history for c in b['calls'])}
        for f,text in raw.items(): residual.append(dict(task_id=s['task_id'],step_id=s['step_id'],field=f,**residuals(text,t['enabled_tools'])))
    af=pd.DataFrame(audits); af.to_csv(REPORT/'history_input_audit.csv',index=False); pd.DataFrame(effective).to_csv(REPORT/'effective_history_length.csv',index=False); pd.DataFrame(residual).to_csv(REPORT/'identity_residuals.csv',index=False)
    p=af.pivot(index=['task_id','step_id','representation'],columns='condition',values='input_hash'); eq=[]
    for rep in ['R1','R3']:
        sub=p.xs(rep,level='representation')
        for a in FACTORS:
            for b in FACTORS: eq.append(dict(representation=rep,left=a,right=b,n=len(sub),identical_rate=(sub[a]==sub[b]).mean()))
    pd.DataFrame(eq).to_csv(REPORT/'input_equivalence_matrix.csv',index=False)
    # Recompute previous rates from canonical raw rankings, not copied summaries.
    path=ROOT/'results/atlas_full_v2/per_sample_results.parquet'
    cols=['task_id','step_id','view','router','condition','mode','history_cap','split','group','ranking','reference_next_tool_set','previous_tools','unique_previous_tools']
    f=pd.read_parquet(path,columns=cols,filters=[('view','==','full'),('mode','==','concat'),('history_cap','==',384),('split','==','test'),('condition','in',['H0','H4','H5'])]); f=f[f['group']!='initial']
    bases={(r.task_id,r.step_id,r.router):json.loads(r.ranking) for r in f[f.condition=='H0'].itertuples()}; rates=[]
    for r in f.itertuples():
        diag=inertia_metrics(json.loads(r.ranking),bases[(r.task_id,r.step_id,r.router)],r.reference_next_tool_set,r.previous_tools,r.unique_previous_tools,r.group)
        rates.append(dict(task_id=r.task_id,step_id=r.step_id,router=r.router,condition=r.condition,group=r.group,**diag))
    rf=pd.DataFrame(rates); verification=rf.groupby(['router','condition','group'])[['gain@1','harm@1','inertia_rank']].mean(); verification.to_csv(REPORT/'phase1_recomputed_statistics.csv')
    assert af.user_preserved.all() and af.input_tokens.max()<=512
    dump(dest/'preflight_metrics.json',dict(tasks=len(tasks),noninitial_samples=len(samples),groups=pd.Series([s['group'] for s in samples]).value_counts().to_dict(),max_input_tokens=int(af.input_tokens.max()),source_inventory_files=len(old),budget_validation='passed',benchmark_role='internal mechanism exploration, not independent confirmation'))
    (REPORT/'phase2_preflight.md').write_text('# Phase II 输入复核\n\n'+json.dumps(load(dest/'preflight_metrics.json'),ensure_ascii=False,indent=2)+'\n\n旧统计从原始ranking重新计算，见phase1_recomputed_statistics.csv；旧文件完整读取/哈希与AST清单保存在data/metadata/phase2。R1为固定字段配额，R2为逐轮RRF，R3是确定性结构表示，均不借用被删字段预算。BGE512 token，旧BM25也被迫使用同一截断文本；H3/H5/H6共享末尾返回导致大量相同输入；旧no_names删除字段后会改变可用后缀。I字段不等于全部身份线索，参数/返回自然名称残留另表统计。用户请求本次全部保留；旧工具文档仍可能超过512，复用已有document_token_audit，LLM菜单另独立确定预算。全部同源数据均标内部探索，不作独立确认。\n',encoding='utf-8')
    return load(dest/'preflight_metrics.json')
