"""Compare separately preserved clipped and atomic JSON identity runs."""
import json
import pandas as pd
from ..common import ROOT,load,dump
from .core import P2,REPORT,bootstrap,key
from .statistics import contrast_weights
from .audit import lines

def run(cfg):
    original=P2/'exp7/main_v1'; atomic=P2/'exp7/atomic_identity_v1'; f=pd.read_parquet(original/'per_sample_results.parquet'); a=pd.read_parquet(atomic/'per_sample_results.parquet'); combined=pd.concat([f,a],ignore_index=True); effects=[]
    for router,g in combined.groupby('router'):
        for group,s in g.groupby('group'):
            for metric in ['hit@1','hit@5']:
                for factor,ix in [('I',(0,)),('O',(2,)),('IxO',(0,2))]:
                    contrasts={}
                    for rep,r in s.groupby('representation'):
                        p=r.pivot(index=['task_id','step_id'],columns='condition',values=metric); contrasts[rep]=sum(p[c]*w for c,w in contrast_weights(ix).items())
                    delta=contrasts['R3_atomic']
                    effects.append(dict(router=router,subgroup=group,metric=metric,factor=factor,representation='R3_atomic',contrast='effect',**bootstrap(delta,delta.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
                    for base in ['R1','R3']:
                        difference=delta-contrasts[base]; effects.append(dict(router=router,subgroup=group,metric=metric,factor=factor,representation='R3_atomic',contrast='difference_from_'+base+'_effect',**bootstrap(difference,difference.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
    out=REPORT/'audits'; pd.DataFrame(effects).to_csv(out/'atomic_identity_effects.csv',index=False)
    original_fields={}; broken=0; records=0; same=0; n=0
    for r in lines(original/'input_audit.jsonl'):
        if r['representation']=='R3' and r['condition']=='F111': original_fields[(r['task_id'],r['step_id'])]=r['field_hashes']
    names=set(load(ROOT/'data/processed/atlas_schemas.json'))
    for r in lines(atomic/'input_audit.jsonl'):
        if r['condition']=='F111':
            base=original_fields[(r['task_id'],r['step_id'])]; assert all(r['field_hashes'][f]==base[f] for f in ['A','O']); same+=1
        if r['condition']=='F100':
            n+=1
            if 'Tool identity:\n' not in r['actual_inputs'][0]: continue
            for line in r['actual_inputs'][0].split('Tool identity:\n',1)[1].splitlines():
                value=json.loads(line)['value']; records+=1; broken+=int(value not in names)
    assert broken==0
    dump(out/'atomic_identity_validation.json',dict(samples=n,complete_identity_records=records,incomplete_identity_records=broken,identical_A_O_pairs=same,scope='Exploratory post-audit condition; original R3 results retained, not silently repaired'))
    return effects

if __name__=='__main__': print('effects',len(run(load(ROOT/'configs/phase2_full.json'))))
