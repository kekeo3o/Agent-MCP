"""Additional absolute/conditional estimates and auditable representative cases."""
import collections
import json
import logging
import numpy as np
import pandas as pd
from .common import ROOT,REPORT,load,dump,CFG,inputs,catalog,context,estimate

def run(cfg,name='main_v2'):
    out=ROOT/'results/phase3/exp13'/name;f=pd.read_parquet(out/'per_sample_results.parquet');tasks,schemas,samples=inputs();_,mapping,_=catalog();cis=[]
    for (router,contrast,subgroup),g in f[(f.representation=='R1')&(f.k=='5')].groupby(['router','contrast','subgroup']):
        for metric in ['base_hit','history_hit','delta_hit','gain','harm','base_server_hit','history_server_hit','delta_server_hit','server_gain','server_exclusion','unused_old_entry','crowd_reference','crowd_server','old_server_menu_share','base_old_share','history_old_share']:
            cis.append(dict(router=router,contrast=contrast,subgroup=subgroup,metric=metric,**estimate(g,g[metric],cfg)))
        for metric,num,den in [('conditional_harm','harm','base_hit'),('conditional_gain','gain','base_miss')]:
            t=g.assign(base_miss=1-g.base_hit).groupby('task_id')[[num,den]].sum();a=t[num].to_numpy();b=t[den].to_numpy();rng=np.random.default_rng(cfg['seed']);idx=rng.integers(0,len(t),(cfg['bootstrap_repeats'],len(t)));bs=np.divide(a[idx].sum(axis=1),b[idx].sum(axis=1),out=np.full(cfg['bootstrap_repeats'],np.nan),where=b[idx].sum(axis=1)>0)
            cis.append(dict(router=router,contrast=contrast,subgroup=subgroup,metric=metric,effect=a.sum()/b.sum() if b.sum() else np.nan,ci_low=float(np.nanquantile(bs,.025)),ci_high=float(np.nanquantile(bs,.975)),n=len(g),n_tasks=len(t),denominator_sum=float(b.sum())))
    pd.DataFrame(cis).to_csv(out/'absolute_and_conditional_ci.csv',index=False)
    counts=[];frequencies=collections.Counter()
    for s in samples.values():
        ctx=context(s,tasks[s['task_id']],mapping)
        counts.append(dict(task_id=s['task_id'],step_id=s['step_id'],subgroup=ctx['group'],revisit_previous_server=ctx['revisit_server'],previously_unseen_server=ctx['unseen_server'],revisit_previous_tool=ctx['revisit_tool'],previously_unseen_tool=ctx['unseen_tool'],target_servers=sorted(ctx['targetservers']),previous_servers=sorted(ctx['oldservers']),unique_history_servers=sorted({mapping[x] for x in ctx['seen']})))
    for t in tasks.values():
        for b in t['batches']:
            frequencies.update(mapping[c['name']] for c in b['calls'])
    pd.DataFrame(counts).to_parquet(out/'detailed_sample_groups.parquet',index=False);dump(out/'natural_server_frequencies.json',dict(frequencies))
    # Server-size and cross/same spillover summaries; never include called tools.
    c=pd.read_parquet(out/'unused_candidate_pairs.parquet');c['server_size_bin']=pd.cut(c.server_menu_count,[0,1,3,5,10,100],labels=['1','2-3','4-5','6-10','11+'])
    summary=c.groupby(['router','subgroup','old_server','server_size_bin'],observed=True).agg(n_candidates=('promotion','size'),n_steps=('step_id','count'),promotion=('promotion','mean'),entry5=('enter5','mean')).reset_index()
    # n_steps must count unique task/step, not repeated candidates/backgrounds.
    actual=c.groupby(['router','subgroup','old_server','server_size_bin'],observed=True).apply(lambda g:len(g[['task_id','step_id']].drop_duplicates()),include_groups=False)
    summary['n_steps']=summary.set_index(['router','subgroup','old_server','server_size_bin']).index.map(actual).to_numpy();summary.to_csv(out/'spillover_server_size.csv',index=False)
    # Main spillover endpoint was frozen across all eligible groups. Cross-only
    # secondary estimates distinguish target-server benefits from old-server bias.
    means=pd.read_parquet(out/'spillover_step_means.parquet')
    means['subgroup']=[samples[(tid,int(step))]['switch_subgroup'] for tid,step in means[['task_id','step_id']].itertuples(index=False,name=None)]
    secondary=[]
    for (router,subgroup),g in means.groupby(['router','subgroup']):
        for metric in ['old_promotion','other_promotion','spillover_difference','old_entry5','other_entry5']:
            secondary.append(dict(router=router,subgroup=subgroup,metric=metric,**estimate(g,g[metric],cfg)))
    pd.DataFrame(secondary).to_csv(out/'spillover_subgroup_bootstrap.csv',index=False)
    candidates=pd.read_parquet(out/'server_exposure_pairs.parquet');candidates=candidates[(candidates.representation=='R1')&(candidates.k=='5')&(candidates.contrast=='identity')]
    selected=[];seen=set()
    for category,mask in [('target_server_crowding',candidates.crowd_server>0),('reference_crowding_only',(candidates.crowd_reference>0)&(candidates.crowd_server==0)),('identity_gain',candidates.gain>0),('no_top5_effect',candidates.delta_hit==0)]:
        pool=candidates[mask].sort_values(['task_id','step_id','router','pair'])
        n=0
        for r in pool.itertuples():
            key=(r.task_id,r.step_id,r.router,r.pair)
            if key in seen:continue
            selected.append((category,r));seen.add(key);n+=1
            if n>=5:break
    rankidx={}
    for x in load(out/'full_ranking_index.json'):rankidx[(x['task_id'],x['step_id'],x['router'])]=x['ranking_by_condition']
    caseout=REPORT/'cases';caseout.mkdir(exist_ok=True);index=[]
    for i,(category,r) in enumerate(selected,1):
        s=samples[(r.task_id,r.step_id)];t=tasks[r.task_id];low,high=r.pair.split('->');ranks=rankidx[(r.task_id,r.step_id,r.router)];ctx=context(s,t,mapping)
        entry=dict(case_id=i,selection_category=category,task_id=r.task_id,step_id=r.step_id,router=r.router,pair=r.pair,user_query=t['user_query'],completed_prefix=t['batches'][:r.step_id],candidate_schemas={x:schemas[x] for x in t['enabled_tools']},server_mapping={x:mapping[x] for x in t['enabled_tools']},reference_tools=s['reference_next_tool_set'],previous_tools=s['previous_tools'],all_seen_tools=sorted(ctx['seen']),baseline_full_ranking=ranks[low],history_full_ranking=ranks[high],new_unused_old_server_top5=[x for x in set(ranks[high][:5])-set(ranks[low][:5]) if x not in ctx['seen'] and mapping[x] in ctx['oldservers']],metrics={k:getattr(r,k) for k in ['base_hit','history_hit','base_server_hit','history_server_hit','crowd_reference','crowd_server']},alternative_path_status='not executed; reference mismatch is not absolute failure')
        dump(caseout/f'case_{i:03d}.json',entry);index.append({k:entry[k] for k in ['case_id','selection_category','task_id','step_id','router','pair']})
    pd.DataFrame(index).to_csv(caseout/'index.csv',index=False)
    dump(out/'supplement_manifest.json',dict(config=cfg,cases=len(index),absolute_ci_rows=len(cis),already_called_candidates_excluded=all(x not in samples[(tid,int(step))]['unique_previous_tools'] for tid,step,x in c[['task_id','step_id','tool_id']].drop_duplicates().itertuples(index=False,name=None))))

if __name__=='__main__':run(load(CFG))
