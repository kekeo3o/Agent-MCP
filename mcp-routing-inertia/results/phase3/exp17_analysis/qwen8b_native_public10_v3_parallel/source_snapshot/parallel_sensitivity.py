"""Expose mixed parallel labels; keep primary groups and outputs unchanged."""
import pandas as pd
from .common import ROOT,CFG,load,start,inputs,catalog,estimate,finish,dump
def run():
    cfg=load(CFG);out=start('parallel_sensitivity','main_v1',cfg);_,_,samples=inputs();mapping=catalog()[1];labels=[]
    for (tid,step),sample in samples.items():
        refs=set(sample['reference_next_tool_set']);previous=set(sample['previous_tools']);oldservers={mapping[t] for t in previous};targets={mapping[t] for t in refs}
        mixed_repeat=bool(refs&previous) and bool(refs-previous)
        mixed_server=bool(targets&oldservers) and bool(targets-oldservers)
        labels.append(dict(task_id=tid,step_id=step,reference_count=len(refs),previous_batch_count=len(previous),previous_server_count=len(oldservers),target_server_count=len(targets),
            mixed_repeat_switch=mixed_repeat,mixed_same_cross=mixed_server,pure_labels=not mixed_repeat and not mixed_server,
            singleton_batches=len(refs)==1 and len(previous)==1))
    labels=pd.DataFrame(labels);labels.to_csv(out/'parallel_label_audit.csv',index=False)
    base=pd.read_parquet(ROOT/'results/phase3/exp13/main_v2/per_sample_results.parquet');base=base[(base.representation=='R1')&(base.contrast=='identity')&(base.k=='5')].copy()
    base=base.rename(columns={'router':'model'})[['task_id','step_id','model','subgroup','delta_hit','delta_server_hit']]
    qwen=pd.read_parquet(ROOT/'results/phase3/exp15/qwen3_8b/combined_analysis_v2/per_sample_results.parquet')
    qwen=qwen.rename(columns={'delta_hit@5':'delta_hit','delta_server_hit@5':'delta_server_hit'})[['task_id','step_id','model','subgroup','delta_hit','delta_server_hit']]
    frame=pd.concat([base,qwen],ignore_index=True).merge(labels,on=['task_id','step_id'],validate='many_to_one');ci=[];summaries=[]
    for subset,mask in [('all',pd.Series(True,index=frame.index)),('pure_labels',frame.pure_labels),('singleton_batches',frame.singleton_batches)]:
        for (model,group),g in frame[mask].groupby(['model','subgroup']):
            summaries.append(dict(subset=subset,model=model,subgroup=group,n=len(g),n_tasks=g.task_id.nunique(),delta_hit=g.delta_hit.mean(),delta_server_hit=g.delta_server_hit.mean()))
            for metric in ['delta_hit','delta_server_hit']:ci.append(dict(subset=subset,model=model,subgroup=group,metric=metric,**estimate(g,g[metric],cfg)))
    counts={}
    for model,g in frame.groupby('model'):
        counts[model]=dict(steps=len(g),parallel_reference_steps=int((g.reference_count>1).sum()),parallel_previous_steps=int((g.previous_batch_count>1).sum()),mixed_repeat_switch=int(g.mixed_repeat_switch.sum()),mixed_same_cross=int(g.mixed_same_cross.sum()))
    finish(out,frame,pd.DataFrame(summaries),pd.DataFrame(ci),dict(status='completed',counts=counts,
        policy='Primaryprioritygroupsunchanged;secondarysubsets expose mixed-reference/previous batches. Hit@Kmeansanyreference tool/anyreference server,notallparallelrequirements.',
        warning='Exploratory sensitivity,not independent replication or causal comparison; source frames use their original differing history/menu budgets.'))
if __name__=='__main__':run()
