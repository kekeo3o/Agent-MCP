"""Separate reference matching, invalid outputs and menu sensitivity after inference."""
import pandas as pd
from ..common import ROOT,load
from .core import P2,bootstrap
from .llm import G

def run(cfg):
    out=P2/'exp10/formal_v1'; f=pd.read_parquet(out/'per_sample_results.parquet'); f['factor_condition']=f.condition.map(G); values=[]; decomposed=[]
    for group,g in f.groupby('group'):
        v=g.pivot(index=['task_id','step_id','menu_seed'],columns='factor_condition',values='valid').astype(int)
        for factor,bit in [('I',0),('A',1),('O',2)]:
            pairs=[(c,c[:bit+1]+'1'+c[bit+2:]) for c in v.columns if c[1+bit]=='0']; delta=sum(v[b]-v[a] for a,b in pairs)/4
            mean=delta.groupby(['task_id','step_id']).mean(); values.append(dict(subgroup=group,factor=factor,metric='valid_output_rate',**bootstrap(mean,mean.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
            for metric in ['hit@1','hit@5']:
                p=g.pivot(index=['task_id','step_id','menu_seed'],columns='factor_condition',values=metric); total=sum(p[b]-p[a] for a,b in pairs)/4; both_valid=sum((p[b]-p[a])*((v[b]==1)&(v[a]==1)) for a,b in pairs)/4
                for part,delta in [('total',total),('both_valid_contribution_all_denominator',both_valid),('invalid_pair_contribution_all_denominator',total-both_valid)]:
                    avg=delta.groupby(['task_id','step_id']).mean(); decomposed.append(dict(subgroup=group,factor=factor,metric=metric,component=part,**bootstrap(avg,avg.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(values).to_csv(out/'output_validity_factorial.csv',index=False); pd.DataFrame(decomposed).to_csv(out/'invalid_preference_decomposition.csv',index=False)
    rows=[]
    for (condition,group),g in f.groupby(['condition','group']):
        p=g.pivot(index=['task_id','step_id'],columns='menu_seed',values='ranking'); valid=g.pivot(index=['task_id','step_id'],columns='menu_seed',values='valid')
        if not {0,1}<=set(p.columns): continue
        for ix,r in p.iterrows():
            a=list(r[0]); b=list(r[1]); both=bool(valid.loc[ix,0] and valid.loc[ix,1]); union=set(a)|set(b)
            rows.append(dict(task_id=ix[0],step_id=ix[1],condition=condition,group=group,both_valid=both,same_ordered_top5=(a==b) if both else None,top5_jaccard=len(set(a)&set(b))/len(union) if both and union else None))
    df=pd.DataFrame(rows); df.to_csv(out/'menu_permutation_per_sample.csv',index=False); df.groupby(['condition','group'])[['both_valid','same_ordered_top5','top5_jaccard']].agg(['mean','count']).to_csv(out/'menu_permutation_summary.csv')
    return values

if __name__=='__main__': print(run(load(ROOT/'configs/phase2_full.json')))
