"""Identity-specific rank events, holding A/O fixed in each of the four factorial pairs."""
import numpy as np
import pandas as pd
from ..common import ROOT,load,dump
from .core import P2,REPORT,bootstrap
from .llm import G

PAIRS=[('F000','F100'),('F010','F110'),('F001','F101'),('F011','F111')]

def retrieval(cfg):
    paths=[P2/'exp7/main_v1/per_sample_results.parquet',P2/'exp7/atomic_identity_v1/per_sample_results.parquet']; f=pd.concat([pd.read_parquet(p) for p in paths if p.exists()],ignore_index=True); pairs=[]
    for (router,rep),g in f.groupby(['router','representation']):
        by={c:s.set_index(['task_id','step_id']) for c,s in g.groupby('condition')}
        for low,high in PAIRS:
            b=by[low]; h=by[high].reindex(b.index); old=b.previous_rank-h.previous_rank; new=h.reference_rank-b.reference_rank; event=(b['group']=='switch')&(old>0)&(new>0)
            for i,ix in enumerate(b.index):
                br=b.iloc[i]; hr=h.iloc[i]
                row=dict(task_id=ix[0],step_id=ix[1],router=router,representation=rep,group=br['group'],pair=low+'->'+high,previous_promotion=float(old.iloc[i]),reference_demotion=float(new.iloc[i]),identity_inertia_event=float(event.iloc[i]),identity_overtakes=float(event.iloc[i] and hr.previous_rank<hr.reference_rank and br.previous_rank>=br.reference_rank))
                for k in [1,3,5]: row.update({f'identity_gain@{k}':float(not br[f'hit@{k}'] and hr[f'hit@{k}']),f'identity_harm@{k}':float(br[f'hit@{k}'] and not hr[f'hit@{k}']),f'identity_inertia_exit@{k}':float(event.iloc[i] and br[f'hit@{k}'] and not hr[f'hit@{k}'])})
                pairs.append(row)
    out=REPORT/'audits'; p=pd.DataFrame(pairs); p.to_parquet(out/'identity_specific_rank_pairs.parquet',index=False); means=p.groupby(['task_id','step_id','router','representation','group']).mean(numeric_only=True).reset_index(); means.to_parquet(out/'identity_specific_rank_per_sample.parquet',index=False); ci=[]
    metrics=[c for c in means if c not in ['task_id','step_id','router','representation','group']]
    for (router,rep,group),g in means.groupby(['router','representation','group']):
        for metric in metrics: ci.append(dict(router=router,representation=rep,subgroup=group,metric=metric,**bootstrap(g[metric],g.task_id,cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(ci).to_csv(out/'identity_specific_rank_bootstrap.csv',index=False)

def rank_movement(before,after,promotion):
    if pd.isna(before) and pd.isna(after): return None
    if pd.isna(before): return True if promotion else False
    if pd.isna(after): return False if promotion else True
    return bool(after<before) if promotion else bool(after>before)

def generative(cfg):
    out=P2/'exp10/formal_v1'; f=pd.read_parquet(out/'per_sample_results.parquet'); f['factor_condition']=f.condition.map(G); by={c:g.set_index(['task_id','step_id','menu_seed']) for c,g in f.groupby('factor_condition')}; rows=[]
    for low,high in PAIRS:
        b=by[low]; h=by[high].reindex(b.index)
        for ix,br in b.iterrows():
            hr=h.loc[ix]; valid=bool(br.valid and hr.valid); promoted=rank_movement(br.previous_rank_top5,hr.previous_rank_top5,True) if valid else None; demoted=rank_movement(br.reference_rank_top5,hr.reference_rank_top5,False) if valid else None; event=br['group']=='switch' and promoted is True and demoted is True
            rows.append(dict(task_id=ix[0],step_id=ix[1],menu_seed=ix[2],group=br['group'],pair=low+'->'+high,valid_pair=valid,old_promotion_known=promoted,new_demotion_known=demoted,identity_inertia_observed_lower_bound=event,identity_inertia_unidentified=bool(valid and br['group']=='switch' and promoted is not False and demoted is not False and not event),identity_inertia_exit5_observed=bool(event and br['hit@5'] and not hr['hit@5'])))
    p=pd.DataFrame(rows); p.to_csv(out/'identity_specific_censored_pairs.csv',index=False); metrics=['valid_pair','identity_inertia_observed_lower_bound','identity_inertia_unidentified','identity_inertia_exit5_observed']; avg=p.groupby(['task_id','step_id','group'])[metrics].mean().reset_index(); ci=[]
    for group,g in avg.groupby('group'):
        for metric in metrics: ci.append(dict(subgroup=group,metric=metric,**bootstrap(g[metric],g.task_id,cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(ci).to_csv(out/'identity_specific_censored_bootstrap.csv',index=False)
    detail=[]; per_pair=p.groupby(['task_id','step_id','group','pair'])[metrics].mean().reset_index()
    for (group,pair),g in per_pair.groupby(['group','pair']):
        for metric in metrics: detail.append(dict(subgroup=group,pair=pair,metric=metric,**bootstrap(g[metric],g.task_id,cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(detail).to_csv(out/'identity_specific_censored_by_pair_bootstrap.csv',index=False)

def run(cfg):
    retrieval(cfg)
    if (P2/'exp10/formal_v1/per_sample_results.parquet').exists(): generative(cfg)
    dump(REPORT/'audits/identity_pair_note.json',dict(definition='Four I0->I1 factorial pairs holding the same A/O fixed; average within step before task bootstrap. Not a global Q-only baseline event.',scope='Full-rank retrieval events; generative Top5 observable lower bound/unknown must not be equated with full-rank rates',exploratory=True))

if __name__=='__main__': run(load(ROOT/'configs/phase2_full.json'))
