"""Recompute old1.7B on the SAME two A/O pairs as new8B, without new generation."""
import numpy as np
import pandas as pd
from .common import ROOT,CFG,load,start,catalog,estimate,finish
from .generative_analysis import visibility

def run():
    cfg=load(CFG);out=start('exp15_baseline','matched300_v1',cfg);mapping=catalog()[1]
    source=pd.read_parquet(ROOT/'results/phase2/exp10/formal_v1/per_sample_results.parquet')
    by={condition:group.set_index(['task_id','step_id','menu_seed']) for condition,group in source.groupby('condition')};rows=[]
    for low,high in [('G0','G1'),('G4','G5')]:
        for index,base in by[low].iterrows():
            hist=by[high].loc[index];oldservers={mapping[t] for t in base.previous_tools};targets={mapping[t] for t in base.reference_next_tool_set}
            row=dict(task_id=index[0],step_id=index[1],menu_seed=index[2],pair=low+'->'+high,subgroup=base.switch_subgroup,
                valid_pair=bool(base.valid and hist.valid))
            for k in [1,3,5]:
                b=visibility(list(base.ranking),base.reference_next_tool_set,oldservers,targets,mapping,k,bool(base.valid))
                h=visibility(list(hist.ranking),base.reference_next_tool_set,oldservers,targets,mapping,k,bool(hist.valid))
                row.update({f'base_hit@{k}':b['hit'],f'history_hit@{k}':h['hit'],f'delta_hit@{k}':h['hit']-b['hit'],
                    f'delta_server_hit@{k}':h['server_hit']-b['server_hit'],f'server_exit@{k}_observed':float(row['valid_pair'] and b['server_hit'] and not h['server_hit'])})
            rows.append(row)
    old=pd.DataFrame(rows).groupby(['task_id','step_id','subgroup']).mean(numeric_only=True).reset_index();old['model']='qwen3_1.7b_q8'
    new=pd.read_parquet(ROOT/'results/phase3/exp15/qwen3_8b/common300_analysis_v2/per_sample_results.parquet')
    assert set(zip(old.task_id,old.step_id))==set(zip(new.task_id,new.step_id))
    metrics=[column for column in old if '@' in column];frame=pd.concat([old,new[old.columns]],ignore_index=True);ci=[]
    for (model,group),g in frame.groupby(['model','subgroup']):
        for metric in metrics:ci.append(dict(model=model,subgroup=group,metric=metric,**estimate(g,g[metric],cfg)))
    differences=[];a=old.set_index(['task_id','step_id']);b=new.set_index(['task_id','step_id']).loc[a.index]
    for group in sorted(set(old.subgroup)):
        mask=a.subgroup==group;g=a[mask].reset_index()
        for metric in ['base_hit@1','base_hit@5','delta_hit@1','delta_hit@5','delta_server_hit@5']:
            differences.append(dict(subgroup=group,metric=metric,contrast='8B_minus_1.7B_same300step_same2backgrounds',**estimate(g,b.loc[mask,metric].to_numpy()-a.loc[mask,metric].to_numpy(),cfg)))
    pd.DataFrame(differences).to_csv(out/'paired_model_differences.csv',index=False)
    finish(out,frame,frame.groupby(['model','subgroup'])[metrics].mean().reset_index(),pd.DataFrame(ci),dict(status='completed',common_steps=300,common_tasks=300,
        comparison='Old8conditions reduced to G0/G1 andG4/G5 only; two menu seeds averaged withinstep. OldTop5truncated;8BTop10grammar.',
        limitation='Parameter count,quantization,Q8vsFP16,Windowsllama.cppvsLinuxTransformers,nativechattemplate,outputKandconstraintprotocolall differ;not a causal model-size experiment.20-task8Bprotocolsensitivity reported separately.',
        no_new_old_model_generations=True,old_full_four_background_result_preserved=True))
    return out
if __name__=='__main__':print(run())
