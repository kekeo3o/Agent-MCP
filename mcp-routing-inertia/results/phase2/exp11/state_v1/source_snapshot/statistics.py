import itertools
import logging
import pathlib,shutil,time
import numpy as np
import pandas as pd
from ..common import ROOT,dump,load
from .core import P2,bootstrap,holm,groups,digest,key
from .history import FACTORS

def contrast_weights(factors):
    # First differences averaged across omitted factors. Pairwise difference-in-differences.
    return {c:np.prod([1 if c[1+i]=='1' else -1 for i in factors])/(2**(3-len(factors))) for c in FACTORS}

def analyze(exp,name,cfg):
    out=P2/exp/name; f=pd.read_parquet(out/'per_sample_results.parquet'); rows=[]
    original=out/'analysis_initial'
    if not original.exists():
        original.mkdir()
        for p in list(out.glob('*.csv'))+[out/'analysis_metrics.json']:
            if p.exists(): shutil.copyfile(p,original/p.name)
    if exp=='exp7':
        for (router,rep),g in f.groupby(['router','representation']):
            for subgroup,sub in groups(g):
                if subgroup not in ['overall','repeat','switch'] or not len(sub): continue
                for metric in ['hit@1','hit@3','hit@5','mrr','inertia_rank','inertia_exit@5']:
                    pivot=sub.pivot(index=['task_id','step_id'],columns='condition',values=metric).dropna()
                    for factors in [(0,),(1,),(2,),(0,1),(0,2),(1,2),(0,1,2)]:
                        w=contrast_weights(factors); delta=sum(pivot[c]*v for c,v in w.items())
                        factor='x'.join('IAO'[i] for i in factors)
                        primary=rep=='R1' and ((factor=='I' and ((subgroup=='switch' and metric in ['hit@1','hit@5']) or (subgroup=='repeat' and metric=='hit@1'))) or (factor=='O' and subgroup=='switch' and metric in ['hit@1','hit@5']) or (factor=='IxO' and subgroup=='switch' and metric in ['hit@1','hit@5']))
                        result=bootstrap(delta,pivot.index.get_level_values('task_id'),cfg['bootstrap_repeats'],cfg['seed'])
                        rows.append(dict(router=router,representation=rep,subgroup=subgroup,metric=metric,factor=factor,primary=primary,family='primary_independent' if primary and router!='hybrid' else 'primary_hybrid' if primary else 'exploratory',**result))
        effects=pd.DataFrame(rows); primary=holm(effects[effects.primary]); effects['p_holm']=np.nan; effects.loc[primary.index,'p_holm']=primary.p_holm
        effects.to_csv(out/'factorial_bootstrap_ci.csv',index=False); effects[~effects.factor.str.contains('x')].to_csv(out/'factorial_effects.csv',index=False); effects[effects.factor.str.contains('x')].to_csv(out/'factorial_interactions.csv',index=False)
        effects.to_csv(out/'bootstrap_ci.csv',index=False)
        performance=[]
        for (router,rep,condition,group),g in f[f.representation=='R1'].groupby(['router','representation','condition','group']):
            performance.append(dict(router=router,representation=rep,condition=condition,group=group,**bootstrap(g['hit@1'],g.task_id,cfg['bootstrap_repeats'],cfg['seed'])))
        pd.DataFrame(performance).to_csv(out/'condition_performance_ci.csv',index=False)
        f.groupby(['router','representation','condition','group'])[['hit@1','hit@3','hit@5','mrr','inertia_rank']].agg(['mean','count']).to_csv(out/'factorial_summary.csv')
    elif exp=='exp8':
        for (router,condition,n,truncated),g in f.groupby(['router','condition','repetition','identity_truncated']):
            for metric in ['previous_rank','reference_rank','previous_promotion','reference_demotion','inertia_rank','previous_overtakes','hit@1','hit@3','hit@5','old_count@5']:
                rows.append(dict(router=router,condition=condition,repetition=n,identity_truncated=truncated,metric=metric,statistic='mean',**bootstrap(g[metric],g.task_id,cfg['bootstrap_repeats'],cfg['seed'])))
        pd.DataFrame(rows).to_csv(out/'repetition_bootstrap.csv',index=False); pd.DataFrame(rows).to_csv(out/'bootstrap_ci.csv',index=False)
        contrasts=[]
        for (router,n),g in f[f.condition!='structured_same_record'].groupby(['router','repetition']):
            for control in ['neutral','low_relevance_tool','query_word']:
                for metric in ['previous_promotion','reference_demotion','inertia_rank','hit@1','hit@5']:
                    p=g[g.condition.isin(['old_identity',control])].pivot(index=['task_id','step_id'],columns='condition',values=metric).dropna()
                    if not len(p): continue
                    contrasts.append(dict(router=router,repetition=n,control=control,metric=metric,family='exploratory',**bootstrap(p.old_identity-p[control],p.index.get_level_values('task_id'),cfg['bootstrap_repeats'],cfg['seed'])))
        pd.DataFrame(contrasts).to_csv(out/'repetition_controls.csv',index=False)
        effects=f.groupby(['router','condition','repetition','identity_truncated'])[['previous_promotion','reference_demotion','inertia_rank','hit@1','hit@3','hit@5','control_token_deviation']].agg(['mean','count']); effects.to_csv(out/'repetition_effects.csv')
        trend=[]
        from scipy.stats import spearmanr
        for (tid,step,router,condition),g in f[f.condition!='structured_same_record'].groupby(['task_id','step_id','router','condition']):
            s=g.sort_values('repetition'); ranks=s.previous_rank.to_numpy(); trend.append(dict(task_id=tid,step_id=step,router=router,condition=condition,spearman_repetitions_old_rank=float(spearmanr(s.repetition,ranks).statistic) if len(set(ranks))>1 else 0,nonincreasing_old_rank=bool(np.all(np.diff(ranks)<=0)),strict_improvement=bool(ranks[-1]<ranks[0]),any_truncated=bool(s.identity_truncated.any())))
        pd.DataFrame(trend).to_csv(out/'within_sample_trends.csv',index=False)
    else:
        for (router,rep),g in f.groupby(['router','representation']):
            # Average mapping seeds within steps before any task resampling.
            means=g.groupby(['task_id','step_id','group','condition'])[['hit@1','hit@3','hit@5','mrr','inertia_rank','previous_promotion']].mean().reset_index()
            base='L0' if rep=='native' else 'L4_none'
            for subgroup,sub in [('overall',means),('repeat',means[means['group']=='repeat']),('switch',means[means['group']=='switch'])]:
                for metric in ['hit@1','hit@5','mrr','previous_promotion','inertia_rank']:
                    p=sub.pivot(index=['task_id','step_id'],columns='condition',values=metric)
                    for cond in p.columns:
                        if cond==base: continue
                        paired=p[[base,cond]].dropna()
                        rows.append(dict(router=router,representation=rep,subgroup=subgroup,condition=cond,baseline=base,metric=metric,family='exploratory',**bootstrap(paired[cond]-paired[base],paired.index.get_level_values('task_id'),cfg['bootstrap_repeats'],cfg['seed'])))
        pd.DataFrame(rows).to_csv(out/'identity_effects.csv',index=False); pd.DataFrame(rows).to_csv(out/'bootstrap_ci.csv',index=False)
    plots(exp,out,cfg)
    dump(out/'analysis_metrics.json',dict(status='completed',bootstrap_repeats=cfg['bootstrap_repeats'],unit='task_id',p_method='centered cluster bootstrap, not a permutation test',primary_adjustment='Holm for predeclared Exp7 endpoints',evidence='Level2 text-representation interventions; not execution'))
    files=[pathlib.Path(__file__),pathlib.Path(__file__).with_name('core.py')]; source={p.name:digest(p) for p in files}; version=key(source,cfg)[:16]; snapshot=out/'analysis_source_snapshots'/version; snapshot.mkdir(parents=True,exist_ok=True)
    for p in files: shutil.copyfile(p,snapshot/p.name)
    dump(out/'analysis_manifest.json',dict(created_unix=time.time(),analysis_sources=source,config=cfg,per_sample_sha256=digest(out/'per_sample_results.parquet'),snapshot=str(snapshot.relative_to(ROOT)),original_analysis_preserved='analysis_initial',note='Analysis version is separate from retrieval-generation start snapshot; no model inference rerun'))

def plots(exp,out,cfg):
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Serif','font.size':9,'pdf.fonttype':42})
    dest=ROOT/'plots/phase2'/exp/out.name; dest.mkdir(parents=True,exist_ok=True)
    def save(fig,name):
        fig.tight_layout()
        for suffix in ['png','pdf']: fig.savefig(dest/f'{name}.{suffix}',dpi=200,bbox_inches='tight')
        plt.close(fig)
    f=pd.read_parquet(out/'per_sample_results.parquet')
    if exp=='exp7':
        e=pd.read_csv(out/'factorial_bootstrap_ci.csv'); performance=pd.read_csv(out/'condition_performance_ci.csv'); fig,axs=plt.subplots(1,3,figsize=(12,3.5),sharey=True)
        for ax,router in zip(axs,['bm25','bge','hybrid']):
            for subgroup in ['repeat','switch']:
                g=performance[(performance.router==router)&(performance['group']==subgroup)].set_index('condition').reindex(FACTORS); y=g.effect.to_numpy()
                ax.errorbar(range(8),y,yerr=np.maximum(0,np.array([y-g.ci_low.to_numpy(),g.ci_high.to_numpy()-y])),marker='o',capsize=2,label=f'{subgroup}, n={int(g.n.iloc[0])}')
            ax.set(xticks=range(8),xticklabels=FACTORS,title=router,ylabel='Reference Hit@1'); ax.tick_params(axis='x',rotation=50); ax.legend(fontsize=7)
        save(fig,'factorial_conditions')
        fig,axs=plt.subplots(1,3,figsize=(11,3.5),sharey=True)
        for ax,router in zip(axs,['bm25','bge','hybrid']):
            for i,sub in enumerate(['repeat','switch']):
                g=e[(e.router==router)&(e.representation=='R1')&(e.subgroup==sub)&(e.metric=='hit@1')&(e.factor.isin(['I','A','O']))].set_index('factor').reindex(['I','A','O'])
                y=g.effect.to_numpy()*100; ax.errorbar(np.arange(3)+(i-.5)*.12,y,yerr=np.maximum(0,np.array([y-g.ci_low.to_numpy()*100,g.ci_high.to_numpy()*100-y])),fmt='o',capsize=3,label=f'{sub}, n={int(g.n.iloc[0])}')
            ax.axhline(0,color='gray'); ax.set(xticks=range(3),xticklabels=['Identity','Arguments','Observations'],title=router,ylabel='Marginal Hit@1 effect (pp)'); ax.legend(fontsize=7)
        save(fig,'factorial_marginal_effects')
        fig,axs=plt.subplots(1,3,figsize=(10,3.2))
        for ax,router in zip(axs,['bm25','bge','hybrid']):
            g=f[(f.router==router)&(f.representation=='R1')&(f['group']=='switch')].copy(); g['I']=g.condition.str[1].astype(int); g['O']=g.condition.str[3].astype(int)
            for identity,s in g.groupby('I'): ax.plot(s.groupby('O')['hit@1'].mean(),marker='o',label=f'I={identity}, n={len(s)//4}')
            ax.set(xticks=[0,1],xlabel='Observation included',ylabel='Reference Hit@1',title=router); ax.legend(fontsize=7)
        save(fig,'identity_observation_interaction')
    elif exp=='exp8':
        e=pd.read_csv(out/'repetition_bootstrap.csv')
        for metric in ['previous_rank','reference_rank','inertia_rank','hit@1','hit@3','hit@5']:
            fig,axs=plt.subplots(1,3,figsize=(11,3.4),sharey=True)
            for ax,router in zip(axs,['bm25','bge','hybrid']):
                for condition,g in e[(e.router==router)&(e.metric==metric)&(~e.identity_truncated)&(e.condition!='structured_same_record')].groupby('condition'):
                    g=g.sort_values('repetition'); y=g.effect.to_numpy(); ax.errorbar(g.repetition,y,yerr=np.maximum(0,np.array([y-g.ci_low.to_numpy(),g.ci_high.to_numpy()-y])),marker='o',capsize=2,label=f'{condition}, n={int(g.n.min())}–{int(g.n.max())}')
                ax.set(xlabel='Diagnostic identity repetitions',ylabel=metric,title=router); ax.legend(fontsize=6)
            save(fig,'repetition_'+metric.replace('@','at'))
    else:
        e=pd.read_csv(out/'identity_effects.csv'); fig,axs=plt.subplots(1,3,figsize=(12,3.4))
        for ax,router in zip(axs,['bm25','bge','hybrid']):
            g=e[(e.router==router)&(e.subgroup=='switch')&(e.metric=='hit@1')]; labels=(g.representation+':'+g.condition).tolist(); y=g.effect.to_numpy()*100
            ax.errorbar(range(len(g)),y,yerr=np.maximum(0,np.array([y-g.ci_low.to_numpy()*100,g.ci_high.to_numpy()*100-y])),fmt='o',capsize=2); ax.axhline(0,color='gray'); ax.set(xticks=range(len(g)),xticklabels=labels,title=router,ylabel='Switch Hit@1 paired effect (pp)'); ax.tick_params(axis='x',rotation=70)
        save(fig,'identity_representation')
