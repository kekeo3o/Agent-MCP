import csv
import json
import logging
import time
import numpy as np
import pandas as pd
from .common import ROOT,PROCESSED,load,dump,setup_run
from .retrieval import Dense,Library,tool_text,history_text,prepare_input,order,rrf,tokenize
from .metrics import retrieval_metrics,inertia_metrics

def run_history(config,name):
    out=setup_run(name,config); start=time.perf_counter()
    tasks=load(PROCESSED/'atlas_tasks.json'); samples=load(PROCESSED/'atlas_samples.json'); schemas=load(PROCESSED/'atlas_schemas.json')
    ids=sorted(tasks)
    if config.get('task_limit'): ids=ids[:config['task_limit']]
    selected=[s for s in samples if s['task_id'] in set(ids)]
    dense=Dense(config); records=[]; audit=[]
    caps=config['history_token_caps']; conditions=config['conditions']; modes=config['modes']
    # Full descriptions only with complete ORIGINAL candidate sets. Name-only includes all parsed tasks.
    for view in ['full','name']:
        for ti,tid in enumerate(ids):
            t=tasks[tid]; ss=[s for s in selected if s['task_id']==tid]
            if view=='full' and not ss[0]['schema_complete']: continue
            enabled=sorted(t['enabled_tools']); texts=[tool_text(schemas[x],view) if x in schemas else x for x in enabled]
            lib=Library(enabled,texts,dense,config)
            inputs={}; batch_texts=[]
            for s in ss:
                for cap in caps:
                    for condition in conditions:
                        if cap!=config.get('primary_history_token_cap',caps[0]) and condition not in ['H0','H3','H5']: continue
                        hist=history_text(t['batches'][:s['step_id']],condition)
                        text,ht,meta=prepare_input(t['user_query'],hist,dense.tokenizer,dense.max_length,cap)
                        inputs[s['step_id'],cap,condition]=(text,ht,meta)
                        batch_texts.extend([text,ht])
            vecs=dense.query(list(dict.fromkeys(batch_texts)))
            vecmap=dict(zip(dict.fromkeys(batch_texts),vecs))
            bases={}
            for s in ss:
                base_text,_,_=inputs[s['step_id'],caps[0],'H0']
                b,d=lib.score(base_text,vecmap[base_text]); bases[s['step_id']]={'bm25':b,'bge':d,'hybrid':rrf([b,d],config['rrf_k'])}
            for s in ss:
                base=bases[s['step_id']]
                for cap in caps:
                    for condition in conditions:
                        if cap!=config.get('primary_history_token_cap',caps[0]) and condition not in ['H0','H3','H5']: continue
                        text,ht,meta=inputs[s['step_id'],cap,condition]
                        qtext,_,_=inputs[s['step_id'],cap,'H0']
                        for mode in modes:
                            tick=time.perf_counter()
                            if mode=='concat' or not ht:
                                b,d=lib.score(text,vecmap[text])
                            else:
                                hb,hd=lib.score(ht,vecmap[ht]); b=rrf([base['bm25'],hb],config['rrf_k']); d=rrf([base['bge'],hd],config['rrf_k'])
                            scoremap={'bm25':b,'bge':d,'hybrid':rrf([b,d],config['rrf_k'])}
                            elapsed=time.perf_counter()-tick
                            for router,score in scoremap.items():
                                ix=order(score); ranked=[enabled[j] for j in ix]; base_ranked=[enabled[j] for j in order(base[router])]
                                metrics=retrieval_metrics(ranked,s['reference_next_tool_set'],config['ks'])
                                diag=inertia_metrics(ranked,base_ranked,s['reference_next_tool_set'],s['previous_tools'],s['unique_previous_tools'],s['group'],config['ks'])
                                r={k:v for k,v in s.items() if k not in ['user_query','enabled_tools','missing_schemas']}
                                ref_indices=[enabled.index(x) for x in s['reference_next_tool_set']]; prev_indices=[enabled.index(x) for x in s['previous_tools']]
                                similarity=float(np.mean(lib.embeddings[prev_indices]@lib.embeddings[ref_indices].T)) if prev_indices else None
                                r.update(view=view,router=router,condition=condition,mode=mode,history_cap=cap,candidate_count=len(enabled),reference_description_chars=float(np.mean([len(texts[j]) for j in ref_indices])),previous_description_chars=float(np.mean([len(texts[j]) for j in prev_indices])) if prev_indices else None,previous_reference_cosine=similarity,ranking=json.dumps(ranked),scores=json.dumps(np.asarray(score).tolist()),top1_score=float(score[ix[0]]),margin=float(score[ix[0]]-score[ix[1]]) if len(ix)>1 else None,ranking_latency_ms=elapsed*1000,**meta,**metrics,**diag)
                                records.append(r)
                            audit.append(dict(task_id=tid,step_id=s['step_id'],view=view,condition=condition,mode=mode,history_cap=cap,input=text if mode=='concat' else [qtext,ht],**meta))
            if ti%25==0:
                logging.info('view=%s tasks=%s/%s rows=%s elapsed=%.1fs',view,ti+1,len(ids),len(records),time.perf_counter()-start)
                dense.save()
            # Flush partial trace per task, so interruption preserves completed results.
            with (out/'input_audit.jsonl').open('a',encoding='utf-8') as f:
                for a in audit: f.write(json.dumps(a,ensure_ascii=False)+'\n')
            audit=[]
            if ti%50==0: pd.DataFrame(records).to_parquet(out/'partial_results.parquet',index=False)
    dense.save(); frame=pd.DataFrame(records); frame.to_parquet(out/'per_sample_results.parquet',index=False)
    frame.to_csv(out/'per_sample_results.csv',index=False)
    numeric=[c for c in frame if c.startswith(('recall@','hit@','ndcg@','gain@','harm@','inertia')) or c in ['mrr','reference_rank','previous_promotion','reference_demotion']]
    summary=frame.groupby(['view','router','condition','mode','history_cap','split','group'],dropna=False)[numeric].agg(['mean','count'])
    summary.to_csv(out/'summary.csv'); dump(out/'metrics.json',dict(status='completed',n_tasks=len(ids),n_samples=len(selected),rows=len(frame),elapsed_seconds=time.perf_counter()-start,metric_scope='reference-tool retrieval; not agent execution',embedding_model=load(ROOT/'data/raw/bge_info.json')['sha']))
    logging.info('Completed rows=%s elapsed=%.1fs',len(frame),time.perf_counter()-start)
