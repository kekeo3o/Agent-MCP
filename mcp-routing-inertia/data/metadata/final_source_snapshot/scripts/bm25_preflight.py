"""Independent real-data parser/retrieval preflight while CUDA wheels download."""
import json
import argparse
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import pandas as pd
from tokenizers import Tokenizer
from rank_bm25 import BM25Okapi
from routing_inertia.common import RAW,PROCESSED,ROOT,load,dump,setup_run
from routing_inertia.retrieval import history_text,prepare_input,tool_text,tokenize,order
from routing_inertia.metrics import retrieval_metrics,inertia_metrics

class Adapter:
    def __init__(self): self.t=Tokenizer.from_file(str(RAW/'bge__tokenizer.json'))
    def encode(self,s,add_special_tokens=True): return self.t.encode(s,add_special_tokens=add_special_tokens).ids
    def decode(self,t,skip_special_tokens=True): return self.t.decode(t,skip_special_tokens=skip_special_tokens)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--config',default='configs/pilot.json'); p.add_argument('--run-name',default='bm25_preflight'); a=p.parse_args()
    config=load(ROOT/a.config); out=setup_run(a.run_name,config); tok=Adapter()
    max_length=config.get('max_length',512); history_cap=config.get('primary_history_token_cap',384)
    tasks=load(PROCESSED/'atlas_tasks.json'); schemas=load(PROCESSED/'atlas_schemas.json'); ss=load(PROCESSED/'atlas_samples.json'); rows=[]
    for tid in sorted(tasks)[:config.get('task_limit')]:
        t=tasks[tid]; ids=sorted(t['enabled_tools'])
        if not set(ids)<=schemas.keys(): continue
        params=config.get('bm25',{})
        bm=BM25Okapi([tokenize(tool_text(schemas[x])) for x in ids],k1=params.get('k1',1.5),b=params.get('b',.75),epsilon=params.get('epsilon',.25)); q,_,_=prepare_input(t['user_query'],'',tok,max_length,history_cap); base=[ids[i] for i in order(bm.get_scores(tokenize(q)))]
        for s in [s for s in ss if s['task_id']==tid]:
            for h in config['conditions']:
                text,_,audit=prepare_input(t['user_query'],history_text(t['batches'][:s['step_id']],h),tok,max_length,history_cap)
                scores=bm.get_scores(tokenize(text)); ranked=[ids[i] for i in order(scores)]
                rows.append(dict(task_id=tid,step_id=s['step_id'],split=s['split'],group=s['group'],condition=h,ranking=json.dumps(ranked),scores=json.dumps(scores.tolist()),**retrieval_metrics(ranked,s['reference_next_tool_set']),**inertia_metrics(ranked,base,s['reference_next_tool_set'],s['previous_tools'],s['unique_previous_tools'],s['group']),**audit))
    f=pd.DataFrame(rows); f.to_csv(out/'per_sample_results.csv',index=False); f.groupby(['condition','group'])[['hit@1','hit@5','mrr','gain@1','harm@1','inertia_rank']].agg(['mean','count']).to_csv(out/'summary.csv')
    dump(out/'metrics.json',dict(status='completed',real_data=True,router='bm25 only',tasks=f.task_id.nunique(),rows=len(f),purpose='Configured raw-task-ID selection; full-description eligible tasks only; parsing and independent BM25 cross-check'))
    print(f.groupby(['condition','group'])[['hit@1','gain@1','harm@1','inertia_rank']].mean().to_string())

if __name__=='__main__': main()
