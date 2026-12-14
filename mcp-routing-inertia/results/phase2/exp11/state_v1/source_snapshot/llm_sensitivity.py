"""Fixed subset length and cross-router field-budget sensitivity (exploratory)."""
import logging,time
import pandas as pd
from ..common import ROOT,load,dump
from .core import P2,start_run,dataset,key,append_rows,bootstrap,digest
from .history import Tokens,components,render,FACTORS
from .statistics import contrast_weights
from . import llm
from .provenance import guard

def run(cfg,name='budget_sensitivity_v1',resume=False):
    formal=P2/'exp10/formal_v1'
    if not (formal/'factorial_effects.csv').exists(): raise RuntimeError('Formal basic analysis must finish first')
    out=start_run('exp10',name,cfg,resume); guard(out,[__file__],resume); llm.server(cfg); tok=Tokens(llm.MODEL_DIR/'qwen_tokenizer.json'); btok=Tokens(); tasks,schemas,_=dataset(dict(cfg,task_limit=None)); panel=load(formal/'selected_samples.json')
    samples=sum([sorted([s for s in panel if s['group']==group],key=lambda s:key(s['task_id'],'llm-budget-sensitivity'))[:cfg['sensitivity']['per_group']] for group in ['repeat','switch']],[]); dump(out/'selected_samples.json',samples); dump(out/'protocol.json',dict(source_sha256=digest(__file__),selection='Task hash, before viewing this subset outcomes',same_model_menu_generation_as_formal=True,length_filler='placeholder is a token-count control, not guaranteed semantically neutral'))
    done=set()
    if (out/'rows.jsonl').exists():
        f=pd.read_json(out/'rows.jsonl',lines=True); done=set(zip(f.task_id,f.step_id,f.condition))
    started=time.perf_counter(); resources=llm.ResourceSampler(); resources.start()
    for i,s in enumerate(samples):
        t=tasks[s['task_id']]; history=t['batches'][:s['step_id']]; native,a=components(history,cfg['llm']['budgets'],tok); small,b=components(history,cfg['budgets'],btok)
        mapping=llm.compact_ids(sorted(t['enabled_tools']),23,s['task_id']); menu,ma=llm.menu_for(t,schemas,mapping,0,tok,cfg)
        for view,values in [('length_matched',native),('bge_fields',small)]:
            for c in FACTORS:
                condition=view+'_'+c
                if (s['task_id'],s['step_id'],condition) in done: continue
                historytext=render('',values,c,tok,view=='length_matched').strip(); result=llm.infer(llm.prompt_payload(t['user_query'],historytext,menu,cfg),cfg,tok); row=llm.evaluate_row(s,condition,0,mapping,result); row.update(representation=view,factor_condition=c,baseline_condition=view+'_F000',history_tokens=tok.n(historytext))
                append_rows(out/'rows.jsonl',[row]); append_rows(out/'llm_router_outputs.jsonl',[dict(task_id=s['task_id'],step_id=s['step_id'],condition=condition,candidate_mapping=mapping,menu_audit=ma,field_audit=a if view=='length_matched' else b,**result)])
        logging.info('Budget sensitivity %s/%s',i+1,len(samples))
    f=pd.read_json(out/'rows.jsonl',lines=True); f.to_parquet(out/'per_sample_results.parquet',index=False); f[~f.valid.astype(bool)].to_csv(out/'invalid_outputs.csv',index=False); f.groupby(['representation','factor_condition','group'])[['hit@1','hit@5','mrr_at5','valid','history_tokens']].agg(['mean','count']).to_csv(out/'summary.csv')
    effects=[]
    native=pd.read_parquet(formal/'per_sample_results.parquet'); native=native[(native.menu_seed==0)&native.task_id.isin({s['task_id'] for s in samples})].copy(); native['representation']='native_formal'; native['factor_condition']=native.condition.map(llm.G)
    together=pd.concat([f,native],ignore_index=True)
    for (rep,group),g in together.groupby(['representation','group']):
        for metric in ['hit@1','hit@5']:
            p=g.pivot(index=['task_id','step_id'],columns='factor_condition',values=metric)
            for factor,ix in [('I',(0,)),('O',(2,)),('IxO',(0,2))]:
                delta=sum(p[c]*w for c,w in contrast_weights(ix).items()); effects.append(dict(representation=rep,subgroup=group,metric=metric,factor=factor,**bootstrap(delta,delta.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(effects).to_csv(out/'bootstrap_ci.csv',index=False); llm.rank_diagnostics(f,out); dump(out/'metrics.json',dict(status='completed',samples=len(samples),attempts=len(f),valid_outputs=int(f.valid.sum()),elapsed_seconds=time.perf_counter()-started,resources=resources.finish(),scope='Small hash-selected sensitivity, not a second confirmation cohort'))

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--config',default='configs/phase2_sensitivity.json'); p.add_argument('--name',default='budget_sensitivity_v1'); p.add_argument('--resume',action='store_true'); a=p.parse_args(); run(load(ROOT/a.config),a.name,a.resume)
