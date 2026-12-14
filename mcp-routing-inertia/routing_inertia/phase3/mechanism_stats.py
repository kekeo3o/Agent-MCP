"""Paired name-view contrasts and randomized displayed-group diagnostic."""
import numpy as np
import pandas as pd
from .common import ROOT,CFG,load,dump,inputs,catalog,estimate
from .exp14 import names_for

def run(cfg):
    out=ROOT/'results/phase3/exp14/main_v1';f=pd.read_parquet(out/'per_sample_results.parquet');tasks,schemas,samples=inputs();_,mapping,_=catalog();rows=[]
    # Exclude the legacy broad replacement mode from scientific mechanism claims.
    g=f[(f['mode']=='explicit_fields')&(f.condition=='F111')]
    avg=g.groupby(['task_id','step_id','router','representation','subgroup'])[['delta_hit','delta_server_hit','spillover_difference']].mean().reset_index()
    for (router,group),s in avg.groupby(['router','subgroup']):
        p=s.pivot(index=['task_id','step_id'],columns='representation',values=['delta_hit','delta_server_hit','spillover_difference'])
        for n in ['N1','N2','N3','N4','N5','N6']:
            for metric in ['delta_hit','delta_server_hit','spillover_difference']:
                v=p[(metric,n)]-p[(metric,'N0')];rows.append(dict(router=router,subgroup=group,contrast=n+' minus N0 identity effect',metric=metric,**estimate(pd.DataFrame({'task_id':v.index.get_level_values(0)}),v.to_numpy(),cfg)))
    pd.DataFrame(rows).to_csv(out/'paired_name_view_contrasts.csv',index=False)
    gout=ROOT/'results/phase3/exp14/group_controls_v2'
    if not (gout/'per_sample_results.parquet').exists():
        raise RuntimeError('Run corrected same-ID group controls first; legacy true/random IDs were not identical')
    gf=pd.read_parquet(gout/'per_sample_results.parquet')
    split=gf[gf.representation.isin(['split_true','split_random'])];bases={(r.task_id,r.step_id,r.router,r.representation,r.mapping_seed):list(r.ranking) for r in split[split.condition=='no_identity'].itertuples()};records=[]
    for r in split[split.condition!='no_identity'].itertuples():
        s=samples[(r.task_id,r.step_id)];ids=sorted(tasks[r.task_id]['enabled_tools']);_,_,assigned=names_for(ids,mapping,r.mapping_seed,r.task_id,'true' if r.representation=='split_true' else 'random');oldlabels={assigned[x] for x in s['previous_tools']};seen=set(s['unique_previous_tools']);rank=list(r.ranking);base=bases[(r.task_id,r.step_id,r.router,r.representation,r.mapping_seed)];rb={t:i for i,t in enumerate(base)};rh={t:i for i,t in enumerate(rank)}
        old=[t for t in ids if t not in seen and assigned[t] in oldlabels];other=[t for t in ids if t not in seen and assigned[t] not in oldlabels]
        if not old or not other:continue
        records.append(dict(task_id=r.task_id,step_id=r.step_id,router=r.router,grouping=r.representation,condition=r.condition,mapping_seed=r.mapping_seed,subgroup=r.subgroup,
            displayed_group_promotion=np.mean([rb[t]-rh[t] for t in old]),other_displayed_group_promotion=np.mean([rb[t]-rh[t] for t in other]),
            label_spillover_difference=np.mean([rb[t]-rh[t] for t in old])-np.mean([rb[t]-rh[t] for t in other]),old_displayed_group_unused_count=len(old)))
    q=pd.DataFrame(records);q.to_parquet(gout/'displayed_group_spillover.parquet',index=False);q=q.groupby(['task_id','step_id','router','grouping','condition','subgroup']).mean(numeric_only=True).reset_index();cis=[]
    for (router,grouping,cond,group),s in q.groupby(['router','grouping','condition','subgroup']):
        cis.append(dict(router=router,grouping=grouping,condition=cond,subgroup=group,metric='label_spillover_difference',**estimate(s,s.label_spillover_difference,cfg)))
    pd.DataFrame(cis).to_csv(gout/'displayed_group_bootstrap.csv',index=False)
    paired=[]
    for (router,subgroup),s in q.groupby(['router','subgroup']):
        p=s.pivot(index=['task_id','step_id'],columns=['grouping','condition'],values='label_spillover_difference')
        for grouping in ['split_true','split_random']:
            x=p[[(grouping,'server_only'),(grouping,'placeholder')]].dropna();v=x[(grouping,'server_only')]-x[(grouping,'placeholder')]
            paired.append(dict(router=router,subgroup=subgroup,contrast=grouping+' server-only minus placeholder',**estimate(pd.DataFrame({'task_id':v.index.get_level_values(0)}),v.to_numpy(),cfg)))
        x=p[[('split_true','server_only'),('split_random','server_only')]].dropna();v=x[('split_true','server_only')]-x[('split_random','server_only')]
        paired.append(dict(router=router,subgroup=subgroup,contrast='true minus random server-only, common eligible steps',**estimate(pd.DataFrame({'task_id':v.index.get_level_values(0)}),v.to_numpy(),cfg)))
    pd.DataFrame(paired).to_csv(gout/'displayed_group_paired_controls.csv',index=False)
    # Audit legacy arbitrary-substring replacements rather than silently calling them valid.
    audit=pd.read_parquet(out/'input_audit.parquet');dump(out/'protocol_audit_amendment.json',dict(legacy_mode='consistent_replacement',scientific_status='excluded from semantics-preserving mechanism conclusions',reason='Replaced standalone server words and substrings inside unrelated words/parameter names; could change true functional text',preserved=True,canonical_name_views='main_v1 explicit_fields',corrected_sensitivity='audited_names_v2 audited_reference_replacement: whole qualified-name references only; functional brand/server clues remain and are counted',legacy_rows=int((f['mode']=='consistent_replacement').sum())))

if __name__=='__main__':run(load(CFG))
