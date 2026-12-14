"""Prespecified-family adjustment and explicit diagnostics for completed outputs."""
import hashlib
import json
import numpy as np
import pandas as pd
from .common import ROOT,CFG,load,dump,estimate,holm,start,finish
from .generative_analysis import evaluate

MODELS=['qwen3_8b','mistral7b_v03']
ENDPOINTS=['delta_hit@5','delta_server_hit@5','unused_old_new_count@5','server_exit@5_observed','within_task_cross_minus_same_hit5']

def family():
    rows=[];available=[]
    for model in MODELS:
        folder=ROOT/'results/phase3/exp15'/model/'combined_analysis_v2'
        exists=(folder/'metrics.json').exists()
        if exists:available.append(model);ci=pd.read_csv(folder/'bootstrap_ci.csv');within=pd.read_csv(folder/'within_task_effect.csv')
        for endpoint in ENDPOINTS:
            if exists:
                row=within.iloc[0].to_dict() if endpoint==ENDPOINTS[-1] else ci[(ci.subgroup=='switch_across_servers')&(ci.metric==endpoint)].iloc[0].to_dict()
            else:row=dict(model=model,metric=endpoint,effect=np.nan,ci_low=np.nan,ci_high=np.nan,p_value=np.nan,n=0,n_tasks=0)
            row.update(available=exists,endpoint=endpoint,family='prespecified_two_model_10',adjustment_p=row['p_value'] if exists else 1.)
            rows.append(row)
    frame=pd.DataFrame(rows);tmp=frame.copy();tmp['p_value']=tmp.adjustment_p
    adjusted=holm(tmp);frame['p_holm']=adjusted.p_holm.where(frame.available)
    name='both_models_v1' if len(available)==2 else 'qwen_only_reserving10_v1'
    out=ROOT/'results/phase3/exp15/global_analysis'/name
    if not out.exists():
        out.mkdir(parents=True);frame.to_csv(out/'primary_holm.csv',index=False)
        dump(out/'metrics.json',dict(status='completed_partial_model_availability' if len(available)<2 else 'completed',family_size=10,available_models=available,
            missing_model_policy='Reserve all10tests;usep1onlyinternallyforconservativeadjustment.Missingmodelsrawp/estimateareNaN,notfabricatedtests.',
            note='Positive exit/event frequency alone is not evidence of a causal server mechanism'))
        dump(out/'run_config.json',dict(config=load(CFG),source_sha256=hashlib.sha256(__import__('pathlib').Path(__file__).read_bytes()).hexdigest(),planned_models=MODELS,endpoints=ENDPOINTS))
        (out/'execution.log').write_text('Adjusted the prespecified10endpointfamily; missing models not silently omitted.\n')
    return frame,out

def protocol(model='qwen3_8b'):
    cfg=load(CFG);out=start('exp15_protocol_analysis',model+'_v1',cfg)
    frames=[evaluate(model,'protocol_smoke20_v1','local_evaluation_metadata.json',protocol=kind) for kind in ['legacy_top5_free','top10_free','top10_grammar']]
    frame=pd.concat(frames,ignore_index=True);numeric=['hit@1','hit@3','hit@5','valid','prompt_tokens','completion_tokens','amortized_latency_seconds']
    avg=frame.groupby(['task_id','step_id','protocol'])[numeric].mean().reset_index();ci=[]
    for kind,g in avg.groupby('protocol'):
        for metric in numeric:ci.append(dict(protocol=kind,metric=metric,**estimate(g,g[metric],cfg)))
    keys=['task_id','step_id','condition','menu_seed'];base=frames[0].set_index(keys)
    for f in frames[1:]:
        high=f.set_index(keys).loc[base.index];paired=base.reset_index()[['task_id','step_id']].copy()
        for metric in ['hit@1','hit@3','hit@5']:
            paired[metric]=high[metric].to_numpy()-base[metric].to_numpy()
            values=paired.groupby(['task_id','step_id'])[metric].mean().reset_index()
            ci.append(dict(protocol=f.protocol.iloc[0]+' minus legacy_top5_free',metric=metric,**estimate(values,values[metric],cfg)))
    finish(out,frame,avg.groupby('protocol')[numeric].mean().reset_index(),pd.DataFrame(ci),dict(status='completed',tasks=avg.task_id.nunique(),evaluation_rows=len(frame),
        warning='20-task exploratory protocol sensitivity, shared samples; mainTop10grammar fixedbeforeoutcomes,neverselectedbyreferencehit'))
    return out

def censoring(model='qwen3_8b'):
    cfg=load(CFG);out=start('exp15_censoring',model+'_v1',cfg)
    frame=pd.read_parquet(ROOT/'results/phase3/exp15'/model/'combined_analysis_v2/per_sample_results.parquet')
    frame=frame.dropna(subset=['unused_old_promotion_observed_lower_bound','unused_other_promotion_observed_lower_bound']).copy()
    frame['promotion_difference_identified_lower']=frame.unused_promotion_lower_bound_difference-frame.unused_other_promotion_unknown_fraction
    frame['promotion_difference_identified_upper']=frame.unused_promotion_lower_bound_difference+frame.unused_old_promotion_unknown_fraction
    metrics=['unused_entry_fraction_difference@5','unused_promotion_lower_bound_difference','promotion_difference_identified_lower','promotion_difference_identified_upper']
    ci=[]
    for group,g in frame.groupby('subgroup'):
        for metric in metrics:ci.append(dict(subgroup=group,metric=metric,**estimate(g,g[metric],cfg)))
    finish(out,frame,frame.groupby('subgroup')[metrics].mean().reset_index(),pd.DataFrame(ci),dict(status='completed',
        interpretation='A difference of two observed promotion lower bounds is NOT itself a lower bound on the true difference. Unseen-tail unknown fractions give an identification interval; interval spanning0doesnotidentify preferential full-rank promotion.',
        entry_at5='Entry intoTop5isidentifiableforvalidTop10outputs;matchedeligibilityrequiresbothcandidategroupsnonempty;no causal claim.'))
    return out
if __name__=='__main__':family();protocol();censoring()
