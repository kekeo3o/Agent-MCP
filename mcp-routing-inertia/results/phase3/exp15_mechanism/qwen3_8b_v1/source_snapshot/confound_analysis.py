"""Availability/transition strata and functional-description semantic matching."""
import json
import logging
import numpy as np
import pandas as pd
from .common import ROOT,CFG,load,dump,start,inputs,catalog,estimate,finish
from ..phase2.engine import CachedDense

def run(cfg,name):
    cfg=dict(cfg,device=cfg.get('semantic_device','cpu'),cache_namespace=cfg.get('semantic_cache_namespace','_phase3_semantic_match'))
    cfg.setdefault('semantic_match_description_cosine_caliper',.1);cfg.setdefault('semantic_match_normalized_rank_caliper',.2)
    out=start('exp13_semantic_matching',name,cfg);tasks,schemas,samples=inputs();_,mapping,_=catalog();base=ROOT/'results/phase3/exp13/main_v2'
    f=pd.read_parquet(base/'per_sample_results.parquet');f=f[(f.representation=='R1')&(f.contrast=='identity')&(f.k=='5')].copy()
    complete={tid:all(bool((schemas[x].get('description') or '').strip()) for x in t['enabled_tools']) for tid,t in tasks.items()};f['description_cohort']=f.task_id.map(lambda t:'all_nonempty_descriptions' if complete[t] else 'contains_empty_description');f['previous_server']=[ '|'.join(sorted({mapping[x] for x in samples[(tid,int(step))]['previous_tools']})) for tid,step in f[['task_id','step_id']].itertuples(index=False,name=None)];f['target_server']=['|'.join(sorted({mapping[x] for x in samples[(tid,int(step))]['reference_next_tool_set']})) for tid,step in f[['task_id','step_id']].itertuples(index=False,name=None)]
    strata=[]
    for by in ['description_cohort','previous_server','target_server']:
        for (router,group,label),g in f.groupby(['router','subgroup',by]):
            for metric in ['base_hit','history_hit','delta_hit','delta_server_hit','server_exclusion','crowd_server']:
                strata.append(dict(router=router,subgroup=group,stratifier=by,stratum=label,metric=metric,**estimate(g,g[metric],cfg)))
    pd.DataFrame(strata).to_csv(out/'stratified_bootstrap.csv',index=False)
    ids=sorted(t for t,v in schemas.items() if (v.get('description') or '').strip());dense=CachedDense(cfg);descriptions=[schemas[t]['description'] for t in ids];vectors=dense.encode(descriptions);desc=dict(zip(ids,vectors));qv=dict(zip(tasks,dense.query([t['user_query'] for t in tasks.values()])));dense.save();raw=pd.read_parquet(base/'unused_candidate_pairs.parquet');rows=[]
    for (tid,step,router,pair),g in raw.groupby(['task_id','step_id','router','pair'],sort=False):
        s=samples[(tid,int(step))];old=[desc[x] for x in s['previous_tools'] if x in desc]
        if len(old)!=len(s['previous_tools']):continue
        g=g[g.tool_id.isin(desc)].copy()
        if not len(g):continue
        g['semantic_query_similarity']=[float(desc[t]@qv[tid]) for t in g.tool_id];g['semantic_old_similarity']=[float(np.mean([desc[t]@v for v in old])) for t in g.tool_id]
        oldtools=g[g.old_server];other=g[~g.old_server]
        if not len(oldtools) or not len(other):continue
        features=['normalized_base_rank','semantic_query_similarity','semantic_old_similarity','name_length','description_length','server_menu_count','natural_call_frequency'];scale=g[features].std(ddof=0).to_numpy();scale[scale<1e-8]=1
        for r in oldtools.itertuples():
            allowed=other[(abs(other.normalized_base_rank-r.normalized_base_rank)<=cfg['semantic_match_normalized_rank_caliper'])&(abs(other.semantic_query_similarity-r.semantic_query_similarity)<=cfg['semantic_match_description_cosine_caliper'])&(abs(other.semantic_old_similarity-r.semantic_old_similarity)<=cfg['semantic_match_description_cosine_caliper'])]
            if not len(allowed):continue
            v=np.asarray([getattr(r,c) for c in features]);dist=np.sqrt(np.mean(((allowed[features].to_numpy()-v)/scale)**2,axis=1));j=int(np.argmin(dist))
            if dist[j]>cfg['matched_candidate_max_distance']:continue
            c=allowed.iloc[j];row=dict(task_id=tid,step_id=step,router=router,pair=pair,subgroup=s['switch_subgroup'],old_tool=r.tool_id,control_tool=c.tool_id,promotion_difference=r.promotion-c.promotion,entry5_difference=float(r.enter5)-float(c.enter5),distance=float(dist[j]))
            for key in features:row[key+'_raw_difference']=getattr(r,key)-c[key]
            rows.append(row)
    match=pd.DataFrame(rows);match.to_parquet(out/'matched_candidate_analysis.parquet',index=False);avg=match.groupby(['task_id','step_id','router','subgroup'])[['promotion_difference','entry5_difference']].mean().reset_index();ci=[]
    for (router,subgroup),g in avg.groupby(['router','subgroup']):
        for metric in ['promotion_difference','entry5_difference']:ci.append(dict(router=router,subgroup=subgroup,metric=metric,**estimate(g,g[metric],cfg)))
    ci=pd.DataFrame(ci);summary=avg.groupby(['router','subgroup'])[['promotion_difference','entry5_difference']].mean().reset_index();finish(out,avg,summary,ci,dict(status='completed',matched_candidate_background_rows=len(match),eligible_steps=avg[['task_id','step_id']].drop_duplicates().shape[0],description_cohort_task_counts=pd.Series(complete).value_counts().to_dict(),functional_similarity='BGE CLS/L2 on actual nonempty descriptions without explicit tool names. Brand clues and actual semantics may remain; not a causal or gold-function matcher.',selection='Predeclared fixed numerical calipers, not outcome-based; descriptive secondary analysis'))
    match.groupby(['router','subgroup']).mean(numeric_only=True).to_csv(out/'match_balance.csv')

if __name__=='__main__':run(load(CFG),'main_v1')
