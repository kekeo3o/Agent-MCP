"""Separate schema-name availability from nonempty natural-language descriptions."""
import pandas as pd
from ..common import ROOT,load,dump
from .core import P2,REPORT,dataset,groups,bootstrap,digest
from .statistics import contrast_weights
from .llm import G

def run(cfg):
    tasks,schemas,_=dataset(dict(cfg,task_limit=None)); rich={tid for tid,t in tasks.items() if all((schemas[n].get('description') or '').strip() for n in t['enabled_tools'])}; sparse=set(tasks)-rich
    cohorts={'all_available_fields_mixed':set(tasks),'all_nonempty_descriptions':rich,'contains_null_or_blank_descriptions':sparse}; f=pd.read_parquet(P2/'exp7/main_v1/per_sample_results.parquet'); f=f[f.representation=='R1']; lpath=P2/'exp10/formal_v1/per_sample_results.parquet'
    if lpath.exists():
        l=pd.read_parquet(lpath); l['condition']=l.condition.map(G); columns=['task_id','step_id','group','switch_subgroup','revisit','unseen_target','condition']; l=l.groupby(columns,dropna=False)[['hit@1','hit@5']].mean().reset_index(); l['router']='qwen3_1.7b_q8'; l['representation']='LLM_native'; f=pd.concat([f,l],ignore_index=True)
    rows=[]
    for cohort,ids in cohorts.items():
        for router,g in f[f.task_id.isin(ids)].groupby('router'):
            for group,s in groups(g):
                if group not in ['overall','repeat','switch','switch_same_server','switch_across_servers'] or not len(s): continue
                for metric in ['hit@1','hit@5']:
                    p=s.pivot(index=['task_id','step_id'],columns='condition',values=metric)
                    for factor,ix in [('I',(0,)),('O',(2,))]:
                        delta=sum(p[c]*w for c,w in contrast_weights(ix).items()); rows.append(dict(description_cohort=cohort,router=router,subgroup=group,metric=metric,factor=factor,**bootstrap(delta,delta.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(rows).to_csv(REPORT/'audits/description_quality_effects.csv',index=False); dump(REPORT/'audits/description_quality_cohorts.json',dict(source_sha256=digest(__file__),cohorts={c:dict(tasks=len(ids),task_ids=sorted(ids)) for c,ids in cohorts.items()},rule='All candidate tools have a nonempty real catalog description; availability-only split, not outcome filtering. Main411 and all formal300 outputs retained.',scope='Post-audit exploratory data-quality sensitivity. Schema-name match does not establish NLD completeness. No missing description fabricated.'))

if __name__=='__main__': run(load(ROOT/'configs/phase2_full.json'))
