"""Optional full-raw-text BM25 sensitivity, a fixed task-hash subset, no BGE clipping."""
from collections import Counter
import logging,time,json
import numpy as np
import pandas as pd
from rank_bm25 import BM25Okapi
from ..common import ROOT,load,dump
from ..retrieval import tokenize,tool_text,order
from ..metrics import retrieval_metrics,inertia_metrics
from .core import dataset,P2,start_run,key,append_rows,bootstrap,digest
from .history import raw_records,render,FACTORS
from .statistics import contrast_weights

def compressed_score(model,text):
    # rank_bm25 sums the score per query occurrence. Collapse duplicate occurrences;
    # mathematically equivalent, floating-point accumulation order may differ.
    counts=Counter(tokenize(text)); scores=np.zeros(model.corpus_size)
    for term,n in sorted(counts.items()):
        if term in model.idf: scores+=n*model.get_scores([term])
    return scores

def run(cfg,name='unbounded_v1',resume=False):
    out=start_run('exp7',name,cfg,resume); tasks,schemas,samples=dataset(cfg); selected=set(sorted(tasks,key=lambda tid:key(tid,'bm25-unbounded'))[:cfg['unbounded']['tasks']]); dump(out/'selected_tasks.json',sorted(selected)); rows=[]; start=time.perf_counter()
    dump(out/'protocol.json',dict(source_sha256=digest(__file__),selection='task-hash, no prior outcome/event selection',query_computation='Occurrence-count weighted BM25; no input truncation. Raw text is deterministically reconstructed from source dataset hashes and render/raw_records snapshot.'))
    completed=set()
    if (out/'rows.jsonl').exists():
        f=pd.read_json(out/'rows.jsonl',lines=True); rows=f.to_dict('records'); completed=set(zip(f.task_id,f.step_id))
    for tid in sorted(selected):
        t=tasks[tid]; ids=sorted(t['enabled_tools']); bm=BM25Okapi([tokenize(tool_text(schemas[n])) for n in ids],**cfg['bm25'])
        for s in [x for x in samples if x['task_id']==tid]:
            if (tid,s['step_id']) in completed: continue
            records=raw_records(t['batches'][:s['step_id']]); values={field:'\n'.join(r[field] for r in records) for field in 'IAO'}; base=[ids[i] for i in order(compressed_score(bm,t['user_query']))]; batch=[]
            for c in FACTORS:
                text=render(t['user_query'],values,c); score=compressed_score(bm,text); ranked=[ids[i] for i in order(score)]; row=dict(task_id=tid,step_id=s['step_id'],group=s['group'],router='bm25',representation='full_raw_unbounded',condition=c,ranking=ranked,scores=score.tolist(),input_sha256=key(text),input_characters=len(text),input_bm25_terms=len(tokenize(text)),**retrieval_metrics(ranked,s['reference_next_tool_set'],[1,3,5]),**inertia_metrics(ranked,base,s['reference_next_tool_set'],s['previous_tools'],s['unique_previous_tools'],s['group'],[1,3,5])); batch.append(row)
            append_rows(out/'rows.jsonl',batch); rows.extend(batch)
        logging.info('Unbounded sensitivity completed task %s',tid)
    f=pd.DataFrame(rows); f.to_parquet(out/'per_sample_results.parquet',index=False); f.groupby(['condition','group'])[['hit@1','hit@3','hit@5','mrr','inertia_rank']].agg(['mean','count']).to_csv(out/'summary.csv'); ci=[]
    for group,g in f.groupby('group'):
        for metric in ['hit@1','hit@5']:
            p=g.pivot(index=['task_id','step_id'],columns='condition',values=metric)
            for factor,ix in [('I',(0,)),('O',(2,)),('IxO',(0,2))]:
                delta=sum(p[c]*w for c,w in contrast_weights(ix).items()); ci.append(dict(subgroup=group,metric=metric,factor=factor,**bootstrap(delta,delta.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(ci).to_csv(out/'bootstrap_ci.csv',index=False); dump(out/'metrics.json',dict(status='completed',tasks=f.task_id.nunique(),samples=f[['task_id','step_id']].drop_duplicates().shape[0],rows=len(f),elapsed_seconds=time.perf_counter()-start,scope='Exploratory full raw text BM25 only; not interchangeable with matched-budget primary'))

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('--config',default='configs/phase2_unbounded.json'); p.add_argument('--name',default='unbounded_v1'); p.add_argument('--resume',action='store_true'); a=p.parse_args(); run(load(ROOT/a.config),a.name,a.resume)
