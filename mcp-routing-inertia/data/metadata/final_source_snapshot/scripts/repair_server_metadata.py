"""Correct server metadata only; preserve original results and assert rankings unchanged."""
import collections
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from routing_inertia.common import ROOT,PROCESSED,load,dump,sha
from routing_inertia.data import classify

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--run-name',default='atlas_full_v2'); args=parser.parse_args()
    out=ROOT/'results'/args.run_name
    if not (out/'metrics.json').exists(): raise RuntimeError('Only repair a completed run')
    if (out/'server_metadata_correction.json').exists(): return
    samples=load(PROCESSED/'atlas_samples.json'); tasks=load(PROCESSED/'atlas_tasks.json'); servers=load(PROCESSED/'server_map.json'); changes=[]
    original=[dict(s) for s in samples]
    for s in samples:
        new=classify(s['reference_next_tool_set'],tasks[s['task_id']]['batches'][:s['step_id']],servers)
        for col in ['server_switch','switch_subgroup']:
            if s[col]!=new[col]: changes.append(dict(task_id=s['task_id'],step_id=s['step_id'],column=col,old=s[col],new=new[col]))
            s[col]=new[col]
    if not changes:
        dump(out/'server_metadata_correction.json',dict(status='audit_passed_no_changes',changed_sample_fields=0,changed_samples=0,effect='Checked explicit-prefix fallback for tools missing historical schemas. Actual dataset server classifications already agree; no result or processed file changed.'))
        print('Server metadata fallback audit: 0 changes required')
        return
    dump(ROOT/'data/metadata/atlas_samples_before_server_metadata_fix.json',original)
    dump(PROCESSED/'atlas_samples.json',samples)
    dump(ROOT/'data/metadata/server_metadata_changes.json',changes)
    f=pd.read_parquet(out/'per_sample_results.parquet'); before=f[['task_id','step_id','view','router','condition','mode','history_cap','ranking','scores']].copy()
    mapping={(s['task_id'],s['step_id']):s for s in samples}
    for col in ['server_switch','switch_subgroup']: f[col]=[mapping[(tid,i)][col] for tid,i in zip(f.task_id,f.step_id)]
    assert before.equals(f[before.columns])
    # Rename originals, then write derived corrected metadata to canonical filenames.
    for ext in ['parquet','csv']:
        source=out/f'per_sample_results.{ext}'; original_path=out/f'per_sample_results_original_server_metadata.{ext}'
        if source.exists(): source.rename(original_path)
    f.to_parquet(out/'per_sample_results.parquet',index=False); f.to_csv(out/'per_sample_results.csv',index=False)
    p=ROOT/'results/exp0/dataset_profile.json'; profile=load(p); dump(ROOT/'data/metadata/dataset_profile_before_server_fix.json',profile)
    profile['atlas']['server_switch']=sum(s['server_switch'] for s in samples)
    profile['atlas']['switch_subgroups']=dict(collections.Counter(s['switch_subgroup'] for s in samples))
    profile['atlas']['server_classification_note']='Known tools use official catalog; unmatched tools use explicit benchmark name prefix, never collapsed into None. Post-run metadata correction only, all rankings/scores unchanged.'
    dump(p,profile)
    dump(out/'server_metadata_correction.json',dict(status='completed',changed_sample_fields=len(changes),changed_samples=len({(x['task_id'],x['step_id']) for x in changes}),effect='Only server_switch/switch_subgroup; all rankings, scores, target IDs, Repeat/Switch and retrieval metrics unchanged; originals preserved.',changes=changes))
    print(json.dumps(dict(changed_fields=len(changes),changed_samples=len({(x['task_id'],x['step_id']) for x in changes}))))

if __name__=='__main__': main()
