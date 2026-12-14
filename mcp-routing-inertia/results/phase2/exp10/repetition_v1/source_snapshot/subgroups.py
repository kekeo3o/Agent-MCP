"""Predefined server/revisit cohorts; descriptive, not outcome-selected subsets."""
import pandas as pd
from ..common import ROOT,load
from .core import P2,REPORT,groups,bootstrap
from .statistics import contrast_weights
from .llm import G

def run(cfg):
    paths=[P2/'exp7/main_v1/per_sample_results.parquet',P2/'exp7/atomic_identity_v1/per_sample_results.parquet']; f=pd.concat([pd.read_parquet(p) for p in paths if p.exists()],ignore_index=True); rows=[]
    for (router,rep),g in f.groupby(['router','representation']):
        for group,s in groups(g):
            if group in ['overall','repeat','switch'] or not len(s): continue
            for metric in ['hit@1','hit@5']:
                p=s.pivot(index=['task_id','step_id'],columns='condition',values=metric)
                for factor,ix in [('I',(0,)),('O',(2,))]:
                    delta=sum(p[c]*w for c,w in contrast_weights(ix).items()); rows.append(dict(router=router,representation=rep,subgroup=group,metric=metric,factor=factor,**bootstrap(delta,delta.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
    llm=P2/'exp10/formal_v1/per_sample_results.parquet'
    if llm.exists():
        f=pd.read_parquet(llm); columns=['task_id','step_id','group','switch_subgroup','revisit','unseen_target','condition']; f=f.groupby(columns,dropna=False)[['hit@1','hit@5']].mean().reset_index(); f['condition']=f.condition.map(G)
        for group,s in groups(f):
            if group in ['overall','repeat','switch'] or not len(s): continue
            for metric in ['hit@1','hit@5']:
                p=s.pivot(index=['task_id','step_id'],columns='condition',values=metric)
                for factor,ix in [('I',(0,)),('O',(2,))]:
                    delta=sum(p[c]*w for c,w in contrast_weights(ix).items()); rows.append(dict(router='qwen3_1.7b_q8',representation='LLM_native',subgroup=group,metric=metric,factor=factor,**bootstrap(delta,delta.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(rows).to_csv(REPORT/'audits/server_revisit_effects.csv',index=False)
    # Hold task, original query, candidate menu and schemas constant. Step/history
    # differences remain, so this is heterogeneity analysis, not server causality.
    raw=pd.read_parquet(P2/'exp7/main_v1/per_sample_results.parquet'); raw=raw[(raw.representation=='R1')&(raw['group']=='switch')]; paired=[]
    for router,g in raw.groupby('router'):
        for metric in ['hit@1','hit@5']:
            p=g.pivot(index=['task_id','step_id','switch_subgroup'],columns='condition',values=metric); delta=sum(p[c]*w for c,w in contrast_weights((0,)).items()); task=delta.rename('effect').reset_index().groupby(['task_id','switch_subgroup']).effect.mean().unstack().dropna(subset=['switch_same_server','switch_across_servers']); difference=task.switch_across_servers-task.switch_same_server
            paired.append(dict(router=router,metric=metric,contrast='across_minus_within_identity_effect_same_task',remaining_confounders='step index, old/new functions, history/state contents and length',**bootstrap(difference,difference.index,cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(paired).to_csv(REPORT/'audits/server_heterogeneity_within_task.csv',index=False)

if __name__=='__main__': run(load(ROOT/'configs/phase2_full.json'))
