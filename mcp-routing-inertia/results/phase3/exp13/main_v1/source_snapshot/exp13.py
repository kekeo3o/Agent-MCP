"""Full-rank server visibility and spillover from immutable Phase II rankings."""
import collections
import json
import logging
import time
import numpy as np
import pandas as pd
from .common import ROOT,REPORT,load,dump,start,catalog,inputs,context,estimate,finish,holm,CFG
from ..retrieval import tokenize

def top_metrics(ranking,k,ctx,mapping):
    top=list(ranking)[:k]; servers=[mapping[t] for t in top]; count=collections.Counter(servers)
    old=sum(s in ctx['oldservers'] for s in servers); target=sum(s in ctx['targetservers'] for s in servers)
    return dict(hit=float(bool(set(top)&ctx['refs'])),server_hit=float(target>0),old_count=old,old_share=old/k,
        target_count=target,target_share=target/k,unique_servers=len(count),hhi=sum((v/k)**2 for v in count.values()))

def pair_metrics(before,after,k,ctx,mapping):
    b=top_metrics(before,k,ctx,mapping); h=top_metrics(after,k,ctx,mapping)
    old_unused={t for t in before if t not in ctx['seen'] and mapping[t] in ctx['oldservers']}
    other_unused={t for t in before if t not in ctx['seen'] and mapping[t] not in ctx['oldservers']}
    entrants=set(after[:k])-set(before[:k]); new_old=entrants&old_unused
    result={f'{a}_{m}':v for a,vals in [('base',b),('history',h)] for m,v in vals.items()}
    result.update({f'delta_{m}':h[m]-b[m] for m in b})
    result.update(gain=float(h['hit']>b['hit']),harm=float(h['hit']<b['hit']),
        server_gain=float(h['server_hit']>b['server_hit']),server_exclusion=float(h['server_hit']<b['server_hit']),
        unused_old_new_count=len(new_old),unused_old_entry=float(bool(new_old)),
        unused_old_entry_fraction=len(new_old)/len(old_unused) if old_unused else np.nan,
        unused_other_new_count=len(entrants&other_unused),
        crowd_reference=float(bool(new_old) and h['hit']<b['hit']),
        crowd_server=float(bool(new_old) and h['server_hit']<b['server_hit']))
    return result

def similarity(a,b):
    return len(a&b)/max(1,len(a|b))

def candidate_rows(before,after,s,t,schemas,mapping,freq,router,pair):
    ctx=context(s,t,mapping); oldctx=set().union(*(set(tokenize(schemas[x].get('description') or '')) for x in ctx['old']))
    query=set(tokenize(t['user_query'])); menu=collections.Counter(mapping[x] for x in before)
    rb={x:i+1 for i,x in enumerate(before)}; rh={x:i+1 for i,x in enumerate(after)}; rows=[]
    for name in before:
        if name in ctx['seen']: continue
        desc=schemas[name].get('description') or ''; words=set(tokenize(desc))
        rows.append(dict(task_id=s['task_id'],step_id=s['step_id'],router=router,pair=pair,tool_id=name,
            old_server=mapping[name] in ctx['oldservers'],base_rank=rb[name],history_rank=rh[name],promotion=rb[name]-rh[name],
            normalized_base_rank=(rb[name]-1)/max(1,len(before)-1),description_query_similarity=similarity(words,query),
            description_old_similarity=similarity(words,oldctx),name_length=len(name),description_length=len(desc),
            server_menu_count=menu[mapping[name]],natural_call_frequency=freq[name],menu_size=len(before),
            enter5=rb[name]>5 and rh[name]<=5,server_id=mapping[name],subgroup=ctx['group']))
    return rows

def matched(rows,cfg):
    features=['normalized_base_rank','description_query_similarity','description_old_similarity','name_length','description_length','server_menu_count','natural_call_frequency']
    matched=[]
    for (tid,step,router,pair),g in rows.groupby(['task_id','step_id','router','pair'],sort=False):
        old=g[g.old_server]; other=g[~g.old_server]
        if not len(old) or not len(other): continue
        a=g[features].to_numpy(float); scale=np.std(a,axis=0); scale[scale<1e-8]=1
        for r in old.itertuples():
            v=np.asarray([getattr(r,f) for f in features]); distances=np.sqrt(np.mean(((other[features].to_numpy()-v)/scale)**2,axis=1)); j=int(np.argmin(distances)); c=other.iloc[j]
            if distances[j]>cfg['matched_candidate_max_distance']: continue
            rec=dict(task_id=tid,step_id=step,router=router,pair=pair,old_tool=r.tool_id,control_tool=c.tool_id,distance=float(distances[j]),promotion_difference=r.promotion-c.promotion,entry5_difference=float(r.enter5)-float(c.enter5),subgroup=r.subgroup)
            for f,z in zip(features,scale): rec[f+'_standardized_difference']=(getattr(r,f)-c[f])/z
            matched.append(rec)
    return pd.DataFrame(matched)

def summarize(frame,spill,cfg,out):
    # Four diagnostic backgrounds first averaged within step. No independent replication.
    ids=['task_id','step_id','router','representation','subgroup','contrast','k']
    f=frame.groupby(ids,sort=False).mean(numeric_only=True).reset_index()
    f.to_parquet(out/'server_exposure_per_sample.parquet',index=False)
    metrics=['base_hit','history_hit','delta_hit','gain','harm','base_server_hit','history_server_hit','delta_server_hit',
        'server_exclusion','base_old_share','history_old_share','delta_old_share','base_hhi','history_hhi','delta_hhi',
        'unused_old_entry','unused_old_new_count','crowd_reference','crowd_server','base_unique_servers','history_unique_servers']
    summ=[]; cis=[]
    keys=['router','representation','subgroup','contrast','k']
    for values,g in f.groupby(keys,sort=False):
        d=dict(zip(keys,values)); summ.append(dict(**d,n=len(g),n_tasks=g.task_id.nunique(),**g[metrics].mean().to_dict()))
        if d['contrast']=='identity' and d['k'] in ['1','5']:
            for metric in ['delta_hit','delta_server_hit','server_exclusion','crowd_reference','crowd_server']:
                cis.append(dict(**d,metric=metric,**estimate(g,g[metric],cfg)))
    summary=pd.DataFrame(summ); ci=pd.DataFrame(cis)
    summary.to_csv(out/'budget_sweep.csv',index=False)
    summary.to_csv(out/'server_exclusion.csv',index=False)
    # Full-rank unused-candidate contrasts, averaged per step before task bootstrap.
    a=spill.groupby(['task_id','step_id','router','pair','old_server'])[['promotion','enter5']].mean().unstack('old_server')
    contrasts=[]
    for (tid,step,router,pair),r in a.iterrows():
        if ('promotion',True) not in r or ('promotion',False) not in r: continue
        if pd.isna(r[('promotion',True)]) or pd.isna(r[('promotion',False)]): continue
        contrasts.append(dict(task_id=tid,step_id=step,router=router,pair=pair,old_promotion=r[('promotion',True)],other_promotion=r[('promotion',False)],
            spillover_difference=r[('promotion',True)]-r[('promotion',False)],old_entry5=r[('enter5',True)],other_entry5=r[('enter5',False)]))
    cs=pd.DataFrame(contrasts).groupby(['task_id','step_id','router']).mean(numeric_only=True).reset_index()
    sp=[]
    for router,g in cs.groupby('router'):
        for metric in ['old_promotion','other_promotion','spillover_difference','old_entry5','other_entry5']:
            sp.append(dict(router=router,metric=metric,**estimate(g,g[metric],cfg)))
    sp=pd.DataFrame(sp); sp.to_csv(out/'server_spillover.csv',index=False); cs.to_parquet(out/'spillover_step_means.parquet',index=False)
    same=[]
    x=f[(f.representation=='R1')&(f.contrast=='identity')&f.subgroup.isin(['switch_same_server','switch_across_servers'])]
    for (router,k),g in x.groupby(['router','k']):
        t=g.groupby(['task_id','subgroup'])[metrics].mean().unstack('subgroup')
        t=t.dropna(subset=[('delta_hit','switch_same_server'),('delta_hit','switch_across_servers')])
        for metric in ['base_hit','history_hit','delta_hit','base_server_hit','history_server_hit','delta_server_hit']:
            for side in ['switch_same_server','switch_across_servers']:
                v=t[(metric,side)]; same.append(dict(router=router,k=k,metric=metric,subgroup=side,**estimate(pd.DataFrame({'task_id':t.index}),v.to_numpy(),cfg)))
            v=t[(metric,'switch_across_servers')]-t[(metric,'switch_same_server')]
            same.append(dict(router=router,k=k,metric=metric,subgroup='cross_minus_same',**estimate(pd.DataFrame({'task_id':t.index}),v.to_numpy(),cfg)))
    same=pd.DataFrame(same); same.to_csv(out/'same_task_server_effects.csv',index=False)
    primary=[]
    for router in ['bm25','bge','hybrid']:
        for metric in ['delta_hit','delta_server_hit','server_exclusion']:
            q=ci[(ci.router==router)&(ci.representation=='R1')&(ci.subgroup=='switch_across_servers')&(ci.k=='5')&(ci.metric==metric)].iloc[0].to_dict(); q['endpoint']=metric; primary.append(q)
        q=sp[(sp.router==router)&(sp.metric=='spillover_difference')].iloc[0].to_dict(); q['endpoint']='unused_old_vs_other_rank_promotion'; primary.append(q)
        q=same[(same.router==router)&(same.k=='5')&(same.metric=='delta_hit')&(same.subgroup=='cross_minus_same')].iloc[0].to_dict(); q['endpoint']='within_task_cross_minus_same_hit5'; primary.append(q)
    p=pd.DataFrame(primary); p['family']='exp13_15_endpoints'; p=holm(p); p.to_csv(out/'primary_holm.csv',index=False)
    return f,summary,ci,sp,same

def run(cfg,name):
    out=start('exp13',name,cfg); tasks,schemas,samples=inputs(); _,mapping,audit=catalog(); audit.to_csv(out/'server_mapping_audit.csv',index=False)
    freq=collections.Counter(c['name'] for t in tasks.values() for b in t['batches'] for c in b['calls'])
    mapping_errors=sorted({x for t in tasks.values() for x in t['enabled_tools'] if x not in mapping})
    if mapping_errors: raise ValueError('Unreliable mapping: '+str(mapping_errors))
    raw=pd.concat([pd.read_parquet(ROOT/'results/phase2/exp7'/p/'per_sample_results.parquet') for p in ['main_v1','atomic_identity_v1']],ignore_index=True)
    exposure=[]; candidates=[]; full_pairs=[]; subcounts=[]
    for (router,rep),g in raw.groupby(['router','representation'],sort=False):
        logging.info('Analyzing %s %s',router,rep)
        for (tid,step),srows in g.groupby(['task_id','step_id'],sort=False):
            s=samples[(tid,step)]; t=tasks[tid]; ctx=context(s,t,mapping); ranks={r.condition:list(r.ranking) for r in srows.itertuples()}
            if router=='bm25' and rep=='R1': subcounts.append(dict(task_id=tid,step_id=step,**{k:v for k,v in ctx.items() if not isinstance(v,set)}))
            pairs=[(a,b,'identity') for a,b in cfg['identity_pairs']]+[('F000','F111','full_history')]
            for low,high,contrast in pairs:
                before=ranks[low]; after=ranks[high]
                assert set(before)==set(t['enabled_tools'])==set(after)
                if rep=='R1' and contrast=='identity': candidates.extend(candidate_rows(before,after,s,t,schemas,mapping,freq,router,low+'->'+high))
                for kval in cfg['ks']:
                    k=len(before) if kval=='All' else min(kval,len(before))
                    exposure.append(dict(task_id=tid,step_id=step,router=router,representation=rep,subgroup=ctx['group'],contrast=contrast,pair=low+'->'+high,k=str(kval),effective_k=k,
                        old_server_menu_share=sum(mapping[x] in ctx['oldservers'] for x in before)/len(before),
                        **pair_metrics(before,after,k,ctx,mapping)))
            if rep=='R1': full_pairs.append(dict(task_id=tid,step_id=step,router=router,ranking_by_condition=ranks))
    frame=pd.DataFrame(exposure); spill=pd.DataFrame(candidates)
    frame.to_parquet(out/'server_exposure_pairs.parquet',index=False); spill.to_parquet(out/'unused_candidate_pairs.parquet',index=False)
    pd.DataFrame(subcounts).to_csv(out/'sample_groups.csv',index=False)
    match=matched(spill,cfg); match.to_csv(out/'matched_candidate_analysis.csv',index=False)
    frame,summary,ci,sp,same=summarize(frame,spill,cfg,out)
    matchavg=match.groupby(['task_id','step_id','router'])[['promotion_difference','entry5_difference']].mean().reset_index()
    mc=[]
    for router,g in matchavg.groupby('router'):
        for metric in ['promotion_difference','entry5_difference']: mc.append(dict(router=router,metric=metric,**estimate(g,g[metric],cfg)))
    pd.DataFrame(mc).to_csv(out/'matched_bootstrap.csv',index=False)
    balance=match.groupby('router').mean(numeric_only=True); balance.to_csv(out/'matched_balance.csv')
    finish(out,frame,summary,ci,dict(status='completed',steps=len(samples),tasks=len(tasks),mapping_errors=mapping_errors,pairs_before_background_average=1616*4,
        primary_family_size=15,spillover=sp.to_dict('records'),matching='within-step nearest neighbor with replacement; descriptive, not causal'))
    dump(out/'full_ranking_index.json',full_pairs)
    return out

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--config',default=str(CFG)); p.add_argument('--name',default='main_v1'); a=p.parse_args(); run(load(a.config),a.name)
