import json
import logging
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from .common import ROOT,PROCESSED,load,dump,split
from .metrics import bootstrap_paired

def uncertainty(frame,out):
    """No fitting/threshold selection: evaluate continuous, predefined risk directions."""
    from scipy.stats import rankdata
    out.mkdir(parents=True,exist_ok=True)
    rows=[]
    frame=frame.copy()
    keys=[x for x in ['task_id','step_id','view','mode','history_cap','condition'] if x in frame]
    identities={}
    for row in frame[keys+['router','ranking']].itertuples(index=False,name=None) if 'ranking' in frame else []:
        identities[tuple(row[:-2])+(row[-2],)]=json.loads(row[-1])
    if identities:
        signals=[]
        for row in frame.to_dict('records'):
            key=tuple(row[k] for k in keys); rank=json.loads(row['ranking'])
            brank=identities.get(key+('bm25',),rank); drank=identities.get(key+('bge',),rank)
            base_key=tuple('H0' if k=='condition' else row[k] for k in keys)
            base=identities.get(base_key+(row['router'],),rank)
            jac=lambda a,b:len(set(a[:5])&set(b[:5]))/len(set(a[:5])|set(b[:5]))
            signals.append(dict(bm25_bge_top1_disagree=int(brank[0]!=drank[0]),bm25_bge_jaccard_risk=1-jac(brank,drank),nohistory_history_top1_disagree=int(rank[0]!=base[0]),nohistory_history_jaccard_risk=1-jac(rank,base)))
        frame=pd.concat([frame.reset_index(drop=True),pd.DataFrame(signals)],axis=1)
    h=frame[(frame.condition=='H5') & (frame['group']!='initial')].copy()
    for key,grp in h.groupby(['view','router','mode','history_cap','split']):
        # Failure=reference absent at rank 1. High risk: lower raw top score/margin.
        y=1-grp['hit@1'].to_numpy()
        signal_specs=[('top1_score',-1),('margin',-1),('previous_exposure@1',1)]+[(s,1) for s in ['bm25_bge_top1_disagree','bm25_bge_jaccard_risk','nohistory_history_top1_disagree','nohistory_history_jaccard_risk'] if s in grp]
        if key[2]=='single_step': signal_specs=[x for x in signal_specs if x[0] in ['top1_score','margin','bm25_bge_top1_disagree','bm25_bge_jaccard_risk']]
        for signal,direction in signal_specs:
            risk=direction*grp[signal].to_numpy(); pos=y.sum(); neg=len(y)-pos
            auc=(rankdata(risk)[y==1].sum()-pos*(pos+1)/2)/(pos*neg) if pos and neg else None
            # Average precision with tied-score groups, not arbitrary within-tie ordering.
            levels=sorted(set(risk),reverse=True); ap=0; last_tp=0
            for v in levels:
                m=risk>=v; tp=y[m].sum(); ap+=(tp-last_tp)/pos*tp/m.sum() if pos else 0; last_tp=tp
            rows.append(dict(zip(['view','router','mode','history_cap','split'],key),signal=signal,n=len(y),failure_rate=float(y.mean()),auroc=auc,average_precision=ap,spearman=float(spearmanr(risk,y).statistic) if len(set(risk))>1 and len(set(y))>1 else None))
    pd.DataFrame(rows).to_csv(out/'uncertainty.csv',index=False)
    pd.DataFrame(rows).to_csv(out/'summary.csv',index=False)
    h.to_parquet(out/'per_sample_results.parquet',index=False); h.to_csv(out/'per_sample_results.csv',index=False)
    dump(out/'metrics.json',dict(status='completed',samples=len(h),signal_groups=len(rows),outcome='reference Hit@1 failure',threshold_selection='none',training='none',ap_note='Tied-score grouped average precision, not trapezoidal PR-AUC.'))
    if (out.parent/'run_config.json').exists(): dump(out/'run_config.json',load(out.parent/'run_config.json'))
    (out/'execution.log').write_text('Completed offline risk-signal evaluation; no fitting or threshold selection. See parent provenance and execution.log.\n',encoding='utf-8')

def analyze(config,name):
    import time
    start=time.perf_counter(); out=ROOT/'results'/name
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s',handlers=[logging.FileHandler(out/'analysis_execution.log',encoding='utf-8'),logging.StreamHandler()],force=True)
    logging.getLogger('fontTools').setLevel(logging.WARNING)
    logging.info('Starting task-level paired analysis: %s',name)
    frame=pd.read_parquet(out/'per_sample_results.parquet')
    primary=frame[(frame.history_cap==config['primary_history_token_cap']) & (frame['group']!='initial')]
    pair_keys=['task_id','step_id','view','router','mode']
    bases=primary[primary.condition=='H0'][pair_keys+['recall@5']].rename(columns={'recall@5':'base_recall@5'})
    primary=primary.merge(bases,on=pair_keys,validate='many_to_one')
    contrasts=[]; summaries=[]
    contrast_frame=pd.concat([primary,primary.assign(group='overall')],ignore_index=True)
    for key,g in contrast_frame.groupby(['view','router','condition','mode','split','group']):
        rec=dict(zip(['view','router','condition','mode','split','group'],key)); rec.update(n_samples=len(g),n_tasks=g.task_id.nunique())
        for k in config['ks']:
            rec.update({f'hit@{k}':g[f'hit@{k}'].mean(),f'recall@{k}':g[f'recall@{k}'].mean(),f'gain@{k}':g[f'gain@{k}'].mean(),f'harm@{k}':g[f'harm@{k}'].mean(),f'gain_conditional@{k}':g[f'gain@{k}'].sum()/max(1,(1-g[f'base_hit@{k}']).sum()),f'harm_conditional@{k}':g[f'harm@{k}'].sum()/max(1,g[f'base_hit@{k}'].sum())})
        rec.update(mrr=g.mrr.mean(),inertia_rank=g.inertia_rank.mean(),previous_overtakes=g.previous_overtakes.mean(),inertia_exit_at1=g['inertia_exit@1'].mean(),previous_promotion=g.previous_promotion.mean(),reference_demotion=g.reference_demotion.mean())
        summaries.append(rec)
        if len(summaries)%50==0: logging.info('Analyzed contrast groups=%s elapsed=%.1fs',len(summaries),time.perf_counter()-start)
        for k in [1,3,5,10]:
            d=g.assign(delta=g[f'gain@{k}']-g[f'harm@{k}'])
            contrasts.append(dict(zip(['view','router','condition','mode','split','group'],key),metric=f'hit@{k}_delta',**bootstrap_paired(d,'delta',config['bootstrap_repeats'],config['seed'])))
        for metric,delta in [('recall@5_delta',g['recall@5']-g['base_recall@5']),('mrr_delta',g.mrr-1/(g.reference_rank-g.reference_demotion)),('inertia_rank_rate',g.inertia_rank)]:
            contrasts.append(dict(zip(['view','router','condition','mode','split','group'],key),metric=metric,**bootstrap_paired(g.assign(delta=delta),'delta',config['bootstrap_repeats'],config['seed'])))
    sf=pd.DataFrame(summaries); sf.to_csv(out/'paired_summary.csv',index=False); dump(out/'paired_bootstrap.json',contrasts)
    # Additional aggregate subgroup tables preserve counts; no causal adjustment implied.
    for column in ['step_id','history_length','previous_streak','previous_tool_count','candidate_count','switch_subgroup','revisit','unseen_target','previous_tool','retained_history_tokens']:
        cols=['view','router','condition','mode','history_cap','split',column]
        primary.groupby(cols,dropna=False)[['hit@1','hit@5','mrr','gain@1','harm@1','inertia_rank','previous_promotion','reference_demotion']].agg(['mean','count']).to_csv(out/f'by_{column}.csv')
    for column in ['previous_reference_cosine','reference_description_chars','previous_description_chars','user_tokens','history_tokens']:
        z=primary.copy(); z['control_bin']=pd.qcut(z[column],4,duplicates='drop').astype(str)
        z.groupby(['view','router','condition','mode','split','group','control_bin'],dropna=False)[['hit@1','gain@1','harm@1','inertia_rank','reference_demotion']].agg(['mean','count']).to_csv(out/f'control_{column}.csv')
    uncertainty(primary,out/'exp5_uncertainty')
    # Cases: deterministic selection across helpful, harmful, unchanged, name ablation; no synthetic text.
    tasks=load(PROCESSED/'atlas_tasks.json'); schemas=load(PROCESSED/'atlas_schemas.json'); cases=[]
    pool=primary[(primary.view=='full') & (primary['mode']=='concat') & (primary.condition=='H5') & (primary.split=='test')]
    seen=set()
    for label,mask in [('inertia',pool.inertia_rank==1),('harm_without_inertia',(pool['harm@1']==1)&(pool.inertia_rank==0)),('gain',pool['gain@1']==1),('no_rank_inertia',pool.inertia_rank==0)]:
        chosen=pool[mask].sort_values(['task_id','step_id','router'])
        count=0
        for _,r in chosen.iterrows():
            key=(r.task_id,int(r.step_id))
            if key in seen: continue
            seen.add(key); count+=1
            t=tasks[r.task_id]; matched=primary[(primary.task_id==r.task_id)&(primary.step_id==r.step_id)&(primary.view=='full')&(primary['mode']=='concat')&(primary.condition.isin(['H0','H1','H3','H5','no_names','dedup_names']))]
            cases.append(dict(case_type=label,task_id=r.task_id,step_id=int(r.step_id),user_query=t['user_query'],reference_tools=r.reference_next_tool_set.tolist() if hasattr(r.reference_next_tool_set,'tolist') else r.reference_next_tool_set,candidates=t['enabled_tools'],candidate_schemas={x:schemas[x] for x in t['enabled_tools']},history_prefix=t['batches'][:int(r.step_id)],rankings=matched[['router','condition','ranking','reference_rank','previous_rank','previous_promotion','reference_demotion','inertia_rank','hit@1']].to_dict('records')))
            if count>=6: break
    dump(out/'review_cases.json',cases)
    text='# 真实案例审查\n\n这些是参考匹配变化，不是已执行错误，也不证明其他工具无效。完整历史见 review_cases.json。\n\n'
    for c in cases:
        text+=f"## {c['case_type']} {c['task_id']} step={c['step_id']}\n\n{c['user_query']}\n\n参考工具：{c['reference_tools']}\n\n候选工具：{c['candidates']}\n\n"
        text+=pd.DataFrame(c['rankings']).drop(columns=['ranking']).to_csv(index=False)+'\n'
    (out/'review_cases.md').write_text(text,encoding='utf-8')
    plots(frame,sf,config,out)
    input_equivalence(out,config)
    logging.info('Analysis completed: %s contrasts, %s real cases',len(contrasts),len(cases))
    dump(out/'analysis_metrics.json',dict(status='completed',bootstrap_contrasts=len(contrasts),review_cases=len(cases),elapsed_seconds=time.perf_counter()-start,bootstrap_unit='task_id',bootstrap_repeats=config['bootstrap_repeats']))

def input_equivalence(out,config):
    """Audit whether truncation makes ostensibly different history conditions identical."""
    import hashlib
    records=[]
    with (out/'input_audit.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            a=json.loads(line)
            if a['history_cap']!=config['primary_history_token_cap'] or a['step_id']==0 or a['condition'] not in ['H3','H5','H6','no_names','dedup_names']: continue
            records.append({k:a[k] for k in ['task_id','step_id','view','mode','condition','history_tokens','retained_history_tokens','history_truncated']}|dict(input_sha256=hashlib.sha256(json.dumps(a['input'],ensure_ascii=False).encode()).hexdigest(),split=split(a['task_id'])))
    f=pd.DataFrame(records); keys=['task_id','step_id','view','mode','split']
    b=f[f.condition=='H5'][keys+['input_sha256','retained_history_tokens']]
    paired=f[f.condition!='H5'].merge(b,on=keys,suffixes=('','_H5'))
    paired['effective_input_identical_to_H5']=paired.input_sha256==paired.input_sha256_H5
    paired.to_csv(out/'input_equivalence_per_sample.csv',index=False)
    summary=paired.groupby(['view','mode','split','condition']).effective_input_identical_to_H5.agg(['mean','count']).reset_index()
    summary.to_csv(out/'input_equivalence_summary.csv',index=False)

def plots(frame,summary,config,out):
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Serif','font.size':10,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})
    dest=ROOT/'plots'/out.name; dest.mkdir(parents=True,exist_ok=True)
    def save(fig,name):
        fig.tight_layout()
        for ext in ['png','pdf']: fig.savefig(dest/f'{name}.{ext}',dpi=220,bbox_inches='tight')
        plt.close(fig)
    f=frame[(frame.view=='full')&(frame.split=='test')&(frame['mode']=='concat')&(frame.history_cap==config['primary_history_token_cap'])&(frame['group']!='initial')]
    conds=['H0','H1','H2','H3','H4','H5','H6','no_names','dedup_names']; conds=[x for x in conds if x in set(f.condition)]
    fig,axs=plt.subplots(1,3,figsize=(13,3.9),sharey=True)
    for ax,router in zip(axs,['bm25','bge','hybrid']):
        for group in ['repeat','switch']:
            y=f[(f.router==router)&(f['group']==group)].groupby('condition')['hit@1'].mean().reindex(conds)
            ax.plot(range(len(conds)),y,marker='o',label=group)
        ax.set(xticks=range(len(conds)),xticklabels=conds,title=router,ylabel='Reference Hit@1'); ax.tick_params(axis='x',rotation=55); ax.legend()
    fig.suptitle('MCP-Atlas | complete schema menus | held-out tasks | history cap '+str(config['primary_history_token_cap']),fontsize=11)
    save(fig,'history_repeat_switch')
    fig,axs=plt.subplots(1,3,figsize=(11,3.3))
    for ax,router in zip(axs,['bm25','bge','hybrid']):
        g=f[(f.router==router)&(f.condition=='H5')].groupby('group')[['gain@1','harm@1']].mean()
        g.plot.bar(ax=ax); ax.set(title=router,ylabel='Fraction of samples'); ax.tick_params(axis='x',rotation=0)
    save(fig,'history_gain_harm')
    for col,name in [('history_length','history_length_inertia'),('previous_streak','streak_inertia'),('previous_tool_count','old_frequency_inertia')]:
        fig,axs=plt.subplots(1,2,figsize=(9,3.4))
        for router in ['bm25','bge','hybrid']:
            g=f[(f.router==router)&(f.condition=='H5')&(f['group']=='switch')].copy(); g['bin']=g[col].clip(upper=6)
            m=g.groupby('bin')[['inertia_rank','reference_demotion']].mean()
            axs[0].plot(m.index,m.inertia_rank,marker='o',label=router); axs[1].plot(m.index,m.reference_demotion,marker='o',label=router)
        axs[0].set(xlabel=col+' (6 = 6+)',ylabel='Rank inertia event rate'); axs[1].set(xlabel=col+' (6 = 6+)',ylabel='Mean reference demotion'); axs[0].legend(); save(fig,name)
    fig,axs=plt.subplots(1,2,figsize=(9,3.3))
    g=f[(f.condition=='H5')&(f['group']=='switch')].groupby('router')[['previous_promotion','reference_demotion']].mean()
    g.plot.bar(ax=axs[0]); axs[0].set(ylabel='Mean rank change'); axs[0].tick_params(axis='x',rotation=0)
    f[(f.condition=='H5')&(f['group']=='switch')].groupby('router')[['inertia_rank','inertia_exit@1','previous_overtakes']].mean().plot.bar(ax=axs[1]); axs[1].tick_params(axis='x',rotation=0); axs[1].set(ylabel='Event rate')
    save(fig,'promotion_demotion_consistency')
    fig,ax=plt.subplots(figsize=(6,3.5))
    z=frame[(frame.view=='full')&(frame.split=='test')&(frame['mode']=='concat')&(frame.condition=='H5')&(frame['group']=='switch')]
    for router,g in z.groupby('router'): ax.plot(g.groupby('history_cap')['hit@1'].mean(),marker='o',label=router)
    ax.set(xlabel='History token cap (user reserved)',ylabel='Switch reference Hit@1'); ax.legend(); save(fig,'history_cap_sensitivity')
    ci=load(out/'paired_bootstrap.json')
    fig,axs=plt.subplots(1,3,figsize=(12,3.9),sharey=True)
    for ax,router in zip(axs,['bm25','bge','hybrid']):
        for gi,group in enumerate(['repeat','switch']):
            rows=[x for x in ci if x['view']=='full' and x['router']==router and x['mode']=='concat' and x['split']=='test' and x['group']==group and x['metric']=='hit@1_delta' and x['condition'] in ['H1','H3','H5']]
            rows.sort(key=lambda x:['H1','H3','H5'].index(x['condition']))
            if not rows: continue
            means=np.array([x['mean'] for x in rows])*100; lows=np.array([x['ci95'][0] for x in rows])*100; highs=np.array([x['ci95'][1] for x in rows])*100
            ax.errorbar(np.arange(len(rows))+(gi-.5)*.12,means,yerr=np.maximum(0,np.vstack([means-lows,highs-means])),fmt='o',capsize=3,label=group)
        ax.axhline(0,color='gray',linewidth=.8); ax.set(xticks=[0,1,2],xticklabels=['H1','H3','H5'],title=router,ylabel='Delta Reference Hit@1 (pp)'); ax.legend()
    fig.suptitle('Task-level paired bootstrap | 95% percentile CI | held-out tasks',fontsize=11); save(fig,'paired_delta_bootstrap')
