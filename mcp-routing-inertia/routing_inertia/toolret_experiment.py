import json
import logging
import time
import numpy as np
import pandas as pd
from scipy.stats import spearmanr,kendalltau
from .common import ROOT,PROCESSED,load,dump,setup_run,split
from .retrieval import Dense,Library,order,rrf,tool_text,prepare_input
from .metrics import retrieval_metrics

def description_experiment(config,dense,out):
    """Atlas true schemas, fixed complete original menus, no generated descriptions."""
    schemas=load(PROCESSED/'atlas_schemas.json'); tasks=load(PROCESSED/'atlas_tasks.json'); samples=load(PROCESSED/'atlas_samples.json')
    dest=out/'exp2_description'; dest.mkdir(exist_ok=True)
    views=config['description_views']; rows=[]; allids=sorted(tasks)
    if config.get('task_limit'): allids=allids[:config['task_limit']]
    for ti,tid in enumerate(allids):
        t=tasks[tid]
        if not set(t['enabled_tools'])<=schemas.keys(): continue
        ids=sorted(t['enabled_tools']); text,_,audit=prepare_input(t['user_query'],'',dense.tokenizer,dense.max_length,0); v=dense.query([text])[0]
        base={}
        for view in views:
            lib=Library(ids,[tool_text(schemas[x],view) for x in ids],dense,config)
            b,d=lib.score(text,v); scores={'bm25':b,'bge':d,'hybrid':rrf([b,d],config['rrf_k'])}
            for router,score in scores.items():
                rank=[ids[i] for i in order(score)]; pos={x:i+1 for i,x in enumerate(rank)}
                if view=='original': base[router]=rank
                old=base[router]; bp={x:i+1 for i,x in enumerate(old)}
                sp=float(spearmanr([pos[x] for x in ids],[bp[x] for x in ids]).statistic); kt=float(kendalltau([pos[x] for x in ids],[bp[x] for x in ids]).statistic)
                for s in [s for s in samples if s['task_id']==tid]:
                    m=retrieval_metrics(rank,s['reference_next_tool_set'],config['ks'])
                    rows.append(dict(task_id=tid,step_id=s['step_id'],split=s['split'],view=view,router=router,ranking=json.dumps(rank),scores=json.dumps(np.asarray(score).tolist()),rank_change=m['reference_rank']-min(bp[x] for x in s['reference_next_tool_set']),top5_jaccard=len(set(rank[:5])&set(old[:5]))/len(set(rank[:5])|set(old[:5])),spearman=sp,kendall=kt,**m))
        if ti%50==0: logging.info('Exp2 tasks=%s/%s',ti+1,len(allids))
    f=pd.DataFrame(rows); f.to_parquet(dest/'per_sample_results.parquet',index=False); f.to_csv(dest/'per_sample_results.csv',index=False)
    f.groupby(['split','router','view'])[['recall@1','recall@3','recall@5','recall@10','mrr','rank_change','top5_jaccard','spearman','kendall']].agg(['mean','count']).to_csv(dest/'summary.csv')
    dump(dest/'metrics.json',dict(status='completed',rows=len(f),dataset='MCP-Atlas complete-menu-schema subset',views=views,note='Original JSON versus full selects name/description/inputSchema; normalized changes JSON field order/spacing, preserves their values. Information views are not all semantic-equivalent format changes.'))
    dump(dest/'run_config.json',config); (dest/'execution.log').write_text('Completed with authentic schemas; see parent execution.log and provenance manifest.\n',encoding='utf-8')
    dense.save()

def run_toolret(config,name):
    config=dict(config,cache_namespace='_toolret')
    out=setup_run(name,config); start=time.perf_counter(); dense=Dense(config)
    description_experiment(config,dense,out)
    tools=pd.read_parquet(PROCESSED/'toolret_tools.parquet').sort_values('id').reset_index(drop=True)
    queries=pd.read_parquet(PROCESSED/'toolret_queries.parquet')
    # Uniform hash ordering across configs, predeclared seed. Retain native query and all native labels.
    import hashlib
    queries=queries.assign(selection=queries.id.map(lambda x:hashlib.sha256((str(config['seed'])+'|'+x).encode()).hexdigest())).sort_values('selection').head(config['toolret_query_limit'])
    ids=tools.id.tolist(); idmap={x:i for i,x in enumerate(ids)}; texts=tools.documentation.tolist()
    logging.info('Exp1 corpus=%s queries=%s',len(ids),len(queries))
    lib=Library(ids,texts,dense,config); dense.save()
    qtexts=[]; qaudits=[]
    for q in queries.to_dict('records'):
        text,_,a=prepare_input(q['query'],'',dense.tokenizer,dense.max_length,0); qtexts.append(text); qaudits.append(a)
    vectors=dense.query(qtexts); dense.save()
    dest=out/'exp1_scale'; dest.mkdir(exist_ok=True); rankdir=dest/'raw_rankings'; rankdir.mkdir(exist_ok=True)
    rows=[]
    for qi,(q,text,vec,audit) in enumerate(zip(queries.to_dict('records'),qtexts,vectors,qaudits)):
        raw_filename=hashlib.sha256(q['id'].encode()).hexdigest()+'.npz'
        labels=json.loads(q['labels']); target_ids=[l['id'] for l in labels]; weights={l['id']:l['relevance'] for l in labels}; target=np.asarray(sorted({idmap[t] for t in target_ids}),dtype=int)
        tick=time.perf_counter(); b,d=lib.score(text,vec); retrieval_ms=(time.perf_counter()-tick)*1000
        similarity=lib.embeddings@lib.embeddings[target].mean(axis=0)
        raw={'bm25_global_scores':b.astype(np.float32),'bge_global_scores':d.astype(np.float32),'targets':target}
        for seed in config['sampling_seeds']:
            rng=np.random.default_rng(seed+int(hashlib.sha256(q['id'].encode()).hexdigest()[:8],16))
            random_order=rng.permutation(len(ids)); target_set=set(target.tolist())
            schemes={'random':random_order,'target_similar':order(similarity),'query_similar':order(d)}
            for scheme,permutation in schemes.items():
                extras=[int(i) for i in permutation if i not in target_set]
                for size in config['toolret_sizes']:
                    n=len(ids) if size=='full' else int(size)
                    if n<len(target): raise ValueError('candidate size smaller than all labels')
                    # All corpus identical across seeds and construction schemes: evaluate it once.
                    if size=='full' and (seed!=config['sampling_seeds'][0] or scheme!='random'): continue
                    ix=np.asarray(sorted(target.tolist()+extras[:n-len(target)]),dtype=int)
                    bs=b[ix]; ds=d[ix]; scoremap={'bm25':bs,'bge':ds,'hybrid':rrf([bs,ds],config['rrf_k'])}
                    key=f'{scheme}_seed{seed}_n{n}'; raw[key+'_candidates']=ix.astype(np.int32)
                    for router,sc in scoremap.items():
                        ranking=ix[order(sc)]; raw[key+'_'+router+'_ranking']=ranking.astype(np.int32)
                        m=retrieval_metrics([ids[i] for i in ranking],target_ids,config['ks'],weights)
                        # Scores preserve float64 RRF; global score arrays plus candidates reconstruct exact rankings.
                        raw[key+'_'+router+'_scores']=np.asarray(sc)
                        rows.append(dict(task_id=q['id'],source_config=q['source_config'],category=q['category'],split=split(q['id']),seed=seed,scheme='full' if size=='full' else scheme,candidate_count=n,router=router,raw_file=raw_filename,raw_key=key,targets=json.dumps(target_ids),top10=json.dumps([ids[i] for i in ranking[:10]]),top1_score=float(sc[order(sc)[0]]),margin=float(sc[order(sc)[0]]-sc[order(sc)[1]]),global_retrieval_ms=retrieval_ms,**audit,**m))
        np.savez_compressed(rankdir/raw_filename,**raw)
        if qi%20==0:
            logging.info('Exp1 queries=%s/%s elapsed=%.1fs',qi+1,len(queries),time.perf_counter()-start)
            pd.DataFrame(rows).to_parquet(dest/'partial_results.parquet',index=False)
    f=pd.DataFrame(rows); f.to_parquet(dest/'per_sample_results.parquet',index=False); f.to_csv(dest/'per_sample_results.csv',index=False)
    summary=f.groupby(['split','router','scheme','seed','candidate_count'])[['recall@1','recall@3','recall@5','recall@10','hit@1','hit@5','mrr','ndcg@10']].agg(['mean','count']); summary.to_csv(dest/'summary.csv')
    dump(dest/'tool_index.json',ids); queries.to_parquet(dest/'selected_queries.parquet',index=False)
    dump(dest/'metrics.json',dict(status='completed',queries=len(queries),corpus=len(ids),rows=len(f),elapsed_seconds=time.perf_counter()-start,bm25_idf='Fixed full-corpus IDF across library scales; RRF ranks recomputed inside candidates.',query_input='query only; original instruction retained but not used',sampling='Uniform query hash selection, nested candidates, preserve all labels; semantic candidates are UNLABELED not verified negatives.',deterministic_conditions='target/query similar sets are identical across seeds; seeds do not supply independent evidence there; full corpus evaluated once'))
    dump(dest/'run_config.json',config); (dest/'execution.log').write_text('Completed; full execution log in parent.\n',encoding='utf-8')
    scale_plots(f,dest)
    # Exp5 single-step continuous signals; never pick a test threshold.
    from .analysis import uncertainty
    u=f[f.scheme=='full'].copy().assign(condition='H5',view='toolret',mode='single_step',history_cap=0,group='single_step')
    u['ranking']=u['top10']
    u['previous_exposure@1']=0
    udest=out/'exp5_toolret'; udest.mkdir(exist_ok=True); uncertainty(u,udest)
    dump(out/'metrics.json',dict(status='completed',elapsed_seconds=time.perf_counter()-start,experiments=['exp1','exp2','exp5']))

def scale_plots(f,out):
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Serif','font.size':10,'pdf.fonttype':42})
    fig,axs=plt.subplots(2,3,figsize=(12,6.5))
    for j,r in enumerate(['bm25','bge','hybrid']):
        for scheme in ['random','target_similar','query_similar']:
            for i,metric in enumerate(['recall@5','mrr']):
                s=f[(f.router==r)&(f.scheme==scheme)&(f.split=='test')].groupby('candidate_count')[metric].mean()
                full=f[(f.router==r)&(f.scheme=='full')&(f.split=='test')]
                if len(full): s.loc[int(full.candidate_count.iloc[0])]=full[metric].mean(); s=s.sort_index()
                axs[i,j].plot(s.index,s,marker='o',label=scheme); axs[i,j].set(xscale='log',xlabel='Candidate library size',ylabel=metric,title=r)
        axs[0,j].legend(fontsize=8)
    fig.tight_layout(); dest=ROOT/'plots'/out.parent.name; dest.mkdir(exist_ok=True)
    for ext in ['png','pdf']: fig.savefig(dest/f'toolret_scale.{ext}',dpi=220)
    plt.close(fig)
