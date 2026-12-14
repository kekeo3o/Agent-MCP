"""Audit actual logical BGE query inputs, distinguishing one vs two encodings.

No inference rerun: only tokenize saved input strings. Retrieval rankings remain immutable.
"""
import functools
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from tokenizers import Tokenizer
from routing_inertia.common import ROOT,RAW,dump,load
from routing_inertia.retrieval import INSTRUCTION

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--run-name',default='atlas_full_v2'); args=parser.parse_args()
    out=ROOT/'results'/args.run_name
    if not (out/'metrics.json').exists(): raise RuntimeError('Run must be completed')
    if (out/'model_input_length_audit.json').exists(): return
    tok=Tokenizer.from_file(str(RAW/'bge__tokenizer.json')); tok.no_truncation()
    limit=load(out/'run_config.json')['config'].get('max_length',512)
    @functools.lru_cache(maxsize=8192)
    def count(text): return len(tok.encode(INSTRUCTION+text).ids)
    keys=['task_id','step_id','view','condition','mode','history_cap']; rows=[]; max_tokens=0
    with (out/'input_audit.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            a=json.loads(line); parts=[a['input']] if isinstance(a['input'],str) else [a['input'][0]]+([a['input'][1]] if a['input'][1] else [])
            lengths=[count(text) for text in parts]; max_tokens=max(max_tokens,max(lengths))
            rows.append({k:a[k] for k in keys}|dict(model_input_count=len(parts),model_input_tokens_list=lengths,model_input_chars_list=[len(INSTRUCTION)+len(t) for t in parts],model_total_input_tokens=sum(lengths),model_max_input_tokens=max(lengths),model_any_input_truncated=any(n>limit for n in lengths)))
    audit=pd.DataFrame(rows); assert not audit.duplicated(keys).any()
    audit.to_parquet(out/'model_input_lengths.parquet',index=False); audit.to_csv(out/'model_input_lengths.csv',index=False)
    f=pd.read_parquet(out/'per_sample_results.parquet'); rankcols=['task_id','step_id','view','router','condition','mode','history_cap','ranking','scores','reference_rank','hit@1','hit@5','mrr']; before=f[rankcols].copy()
    f=f.merge(audit,on=keys,validate='many_to_one',sort=False)
    assert len(f)==len(before) and f[rankcols].equals(before)
    f['budgeted_concat_input_tokens']=f['input_tokens']; f['budgeted_concat_input_chars']=f['input_chars']
    f['input_tokens']=f['model_total_input_tokens']; f['input_chars']=f.model_input_chars_list.map(sum); f['actual_model_truncated']=f.model_any_input_truncated
    for ext in ['parquet','csv']:
        source=out/f'per_sample_results.{ext}'; backup=out/f'per_sample_results_original_input_lengths.{ext}'
        if source.exists(): source.rename(backup)
    f.to_parquet(out/'per_sample_results.parquet',index=False); f.to_csv(out/'per_sample_results.csv',index=False)
    summary=audit.groupby(['view','condition','mode','history_cap'])[['model_total_input_tokens','model_max_input_tokens','model_input_count','model_any_input_truncated']].agg(['mean','max','count'])
    summary.to_csv(out/'model_input_length_summary.csv')
    dump(out/'model_input_length_audit.json',dict(status='completed',logical_input_records=len(audit),actual_max_single_input_tokens=max_tokens,truncated_logical_records=int(audit.model_any_input_truncated.sum()),instruction=INSTRUCTION,note='Concat uses one active query. Separate RRF uses query and nonempty history independently, each with the BGE instruction. Counts are logical inputs underlying cached vectors, not per-trial billed/API usage. Legacy concatenated length estimate is preserved as budgeted_concat_input_*; original results and saved input strings remain unchanged. All rankings, scores and retrieval metrics asserted identical.'))
    print(json.dumps(load(out/'model_input_length_audit.json'),ensure_ascii=True))

if __name__=='__main__': main()
