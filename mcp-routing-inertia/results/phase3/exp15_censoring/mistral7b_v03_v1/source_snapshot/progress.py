"""Task-progress sensitivity using archived candidate-blind Phase II extractions."""
import json
import numpy as np
import pandas as pd
from .common import ROOT,CFG,load,dump,start,inputs,catalog,estimate,finish
from .exp14 import metrics,hashed
from ..phase2.history import Tokens,components,render
from ..phase2.engine import CachedDense
from ..retrieval import Library,tool_text,rrf,order,INSTRUCTION

def run(cfg,name):
    out=start('exp14_progress',name,cfg);tasks,schemas,samples=inputs();_,mapping,_=catalog();tok=Tokens();dense=CachedDense(cfg)
    p=ROOT/'results/phase2/exp11/state_v1/extractions.jsonl'; extracts=[json.loads(l) for l in p.read_text(encoding='utf8').splitlines()];source={}
    for r in extracts:source[(r['task_id'],r['step_id'],r['kind'])]=r
    rows=[];audits=[]
    for tid,step in sorted({(r['task_id'],r['step_id']) for r in extracts}):
        t=tasks[tid];s=samples[(tid,step)];ids=sorted(t['enabled_tools']);lib=Library(ids,[tool_text(schemas[x]) for x in ids],dense,cfg)
        full,_=components(t['batches'][:step],cfg['budgets'],tok);recent,_=components(t['batches'][step-1:step],cfg['budgets'],tok)
        state=source[(tid,step,'state')];summary=source[(tid,step,'summary')]
        assert state['source_hash']==summary['source_hash']
        views={'P0':t['user_query'],'P1':render(t['user_query'],full,'F011'),'P2':render(t['user_query'],recent,'F011'),
            'P3_state':t['user_query']+'\nVisible-prefix extracted state (unverified):\n'+tok.clip(state['output'],160),
            'P3_summary':t['user_query']+'\nVisible-prefix summary (unverified):\n'+tok.clip(summary['output'],160)}
        plans=[]
        # Add the SAME full I to state and summary to ask if identity effect survives clearer state.
        for label,text in views.items():
            for identity in [False,True]:
                field=recent['I'] if label=='P2' else full['I']
                x=text+('\nPast tool identity:\n'+field if identity else '')
                plans.append((label,identity,x))
        vectors=dense.query([x for _,_,x in plans]);bases={}
        for (label,identity,text),v in zip(plans,vectors):
            if tok.n(INSTRUCTION+text,True)>512:raise ValueError('Progress representation overflow')
            bm,ds=lib.score(text,v);rankings={r:[ids[i] for i in order(a)] for r,a in {'bm25':bm,'bge':ds,'hybrid':rrf([bm,ds],cfg['rrf_k'])}.items()}
            if not identity:bases[label]=rankings
            for router,rank in rankings.items():rows.append(dict(task_id=tid,step_id=step,router=router,condition=label,identity=identity,subgroup=s['switch_subgroup'],ranking=rank,**metrics(rank,bases[label][router],s,t,mapping)))
            audits.append(dict(task_id=tid,step_id=step,condition=label,identity=identity,input_text=text,input_tokens=tok.n(INSTRUCTION+text,True),source_hash=state['source_hash'],state_evidence_audit=json.dumps(state.get('evidence_audit',{})),raw_source_fields='candidate-blind past only'))
    f=pd.DataFrame(rows);pd.DataFrame(audits).to_parquet(out/'input_audit.parquet',index=False);dense.save();summ=[];ci=[]
    for (router,cond,identity,subgroup),g in f.groupby(['router','condition','identity','subgroup']):
        d=dict(router=router,condition=cond,identity=identity,subgroup=subgroup);summ.append(dict(**d,n=len(g),n_tasks=g.task_id.nunique(),**g[['base_hit','history_hit','delta_hit','delta_server_hit','server_exclusion','spillover_difference']].mean().to_dict()))
        if identity:
            for metric in ['delta_hit','delta_server_hit','spillover_difference']:ci.append(dict(**d,metric=metric,**estimate(g,g[metric],cfg)))
    finish(out,f,pd.DataFrame(summ),pd.DataFrame(ci),dict(status='completed',tasks=30,scope='Small inherited panel; state format and semantic errors retained. No P4 human annotations. Identity=false for P1/P2 holds corresponding A/O; Identity=true restores full/recent identity.',extractions_regenerated=False))

if __name__=='__main__':run(load(CFG),'main_v1')
