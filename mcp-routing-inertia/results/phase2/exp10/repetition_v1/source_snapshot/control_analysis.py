"""Matched saved-output controls; no outcome-conditioned selection."""
import numpy as np
import pandas as pd
from ..common import ROOT,load,dump
from .core import P2,REPORT,bootstrap

def run(cfg):
    out=REPORT/'audits'; out.mkdir(exist_ok=True); f=pd.read_parquet(P2/'exp8/main_v1/per_sample_results.parquet'); rows=[]
    for (router,cond,n),g in f.groupby(['router','condition','repetition']):
        v=g.control_token_deviation.dropna(); rows.append(dict(router=router,condition=cond,repetition=n,n=len(g),exact_fraction=float((v==0).mean()) if len(v) else None,within2_fraction=float((v.abs()<=2).mean()) if len(v) else None,max_abs_deviation=float(v.abs().max()) if len(v) else None,truncated=int(g.identity_truncated.sum())))
    pd.DataFrame(rows).to_csv(out/'control_length_matching.csv',index=False)
    baseline=f[(f.condition=='old_identity')&(f.repetition==0)].set_index(['task_id','step_id','router']); di=[]
    for r in f[f.condition.isin(['old_identity','low_relevance_tool'])].to_dict('records'):
        b=baseline.loc[(r['task_id'],r['step_id'],r['router'])]; rank=list(r['ranking']).index(r['intervention_identity'])+1; rank0=list(b.ranking).index(r['intervention_identity'])+1
        di.append(dict(task_id=r['task_id'],step_id=r['step_id'],router=r['router'],condition=r['condition'],repetition=r['repetition'],identity_truncated=r['identity_truncated'],control_token_deviation=r['control_token_deviation'],intervention_rank=rank,intervention_base_rank=rank0,intervention_promotion=rank0-rank,attainable_promotion_fraction=(rank0-rank)/(rank0-1) if rank0>1 else np.nan))
    d=pd.DataFrame(di); d.to_parquet(out/'repeated_candidate_diagnostics.parquet',index=False); means=[]; contrasts=[]
    for (router,condition,n),g in d.groupby(['router','condition','repetition']):
        for subset,sub in [('all',g),('within2_tokens',g[(g.control_token_deviation.abs()<=2)&(~g.identity_truncated)])]:
            for metric in ['intervention_promotion','attainable_promotion_fraction']:
                means.append(dict(router=router,condition=condition,repetition=n,subset=subset,metric=metric,**bootstrap(sub[metric],sub.task_id,cfg['bootstrap_repeats'],cfg['seed'])))
    for (router,n),g in d.groupby(['router','repetition']):
        p=g.pivot(index=['task_id','step_id'],columns='condition',values='control_token_deviation'); allowed=set(p[(p.low_relevance_tool.abs()<=2)&(p.old_identity.abs()<=2)].index)
        for metric in ['intervention_promotion','attainable_promotion_fraction']:
            p=g.pivot(index=['task_id','step_id'],columns='condition',values=metric); p=p[p.index.isin(allowed)].dropna(); delta=p.old_identity-p.low_relevance_tool
            contrasts.append(dict(router=router,repetition=n,metric=metric,contrast='old_minus_low_relevance_own_promotion',length_tolerance=2,**bootstrap(delta,delta.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(means).to_csv(out/'repeated_candidate_matched_means.csv',index=False); pd.DataFrame(contrasts).to_csv(out/'repeated_candidate_matched_contrasts.csv',index=False)
    check=f[(f.router=='bm25')&(f.condition=='low_relevance_tool')&(f.repetition==1)]
    dump(out/'control_analysis_note.json',dict(selection='Only source token difference <=2, not outcome selection; descriptive post-audit sensitivity',low_relevance_is_reference=sum(r.intervention_identity in r.reference_next_tool_set for r in check.itertuples()),samples=len(check),caution='Low relevance is a lexical proxy, NOT verified irrelevance. Do not exclude reference-overlap cases post hoc. Different candidates have different baseline rank; attainable promotion excludes rank1 because no upward move is possible. This is not a new confirmatory endpoint.'))
    return len(d)

if __name__=='__main__': print(run(load(ROOT/'configs/phase2_full.json')))
