"""Outcome-blind 500-step panel: original 300 plus 200 within-task controls."""
import collections
import json
from .common import ROOT,CFG,load,dump,inputs
from .llm_jobs import h,write_jobs
from ..phase2.llm import compact_ids,menu_for,prompt_payload
from ..phase2.history import Tokens,components,render

def run():
    tasks,schemas,samples=inputs();out=ROOT/'data/processed/phase3/llm';original=load(ROOT/'results/phase2/exp10/formal_v1/selected_samples.json');chosen={(s['task_id'],s['step_id']):s for s in original};common_tasks={s['task_id'] for s in original}
    target={'switch_same_server':200,'switch_across_servers':200};counts=collections.Counter(s['switch_subgroup'] for s in original)
    for s in sorted(original,key=lambda s:h(('phase3-paired-extension',s['task_id']))):
        opposite={'switch_same_server':'switch_across_servers','switch_across_servers':'switch_same_server'}.get(s['switch_subgroup'])
        if opposite is None or counts[opposite]>=target[opposite]:continue
        eligible=[x for (tid,step),x in samples.items() if tid==s['task_id'] and x['switch_subgroup']==opposite and (tid,step) not in chosen]
        if eligible:
            x=min(eligible,key=lambda x:h(('phase3-opposite-step',x['task_id'],x['step_id'])));chosen[(x['task_id'],x['step_id'])]=x;counts[opposite]+=1
    for subgroup,n in target.items():
        eligible=sorted([s for k,s in samples.items() if s['switch_subgroup']==subgroup and k not in chosen],key=lambda s:(s['task_id'] not in common_tasks,h(('phase3-quota-fill',s['task_id'],s['step_id']))))
        for s in eligible:
            if counts[subgroup]>=n:break
            chosen[(s['task_id'],s['step_id'])]=s;counts[subgroup]+=1
    extra=[s for k,s in chosen.items() if k not in {(x['task_id'],x['step_id']) for x in original}]
    cfg=load(ROOT/'configs/phase2_llm_formal.json');tok=Tokens(ROOT/'.cache/phase2/qwen_tokenizer.json');jobs=[];meta=[]
    conds={'G0_no_history':'F000','G1_identity':'F100','G2_arguments_observations':'F011','G3_full_history':'F111'}
    for s in extra:
        t=tasks[s['task_id']];values,_=components(t['batches'][:s['step_id']],cfg['llm']['budgets'],tok);mapping=compact_ids(sorted(t['enabled_tools']),23,s['task_id'])
        for seed in [0,1]:
            menu,ma=menu_for(t,schemas,mapping,seed,tok,cfg)
            for cond,factor in conds.items():
                history=render('',values,factor).strip();payload=prompt_payload(t['user_query'],history,menu,cfg);k=min(10,len(mapping));messages=payload['messages'];messages[0]['content']=messages[0]['content'].replace('exactly five distinct IDs',f'exactly {k} distinct IDs')
                job=dict(messages=messages,allowed_ids=sorted(mapping.values()),output_k=k,grammar=True,max_new_tokens=256);job['job_id']=h(job);jobs.append(job)
                meta.append(dict(job_id=job['job_id'],task_id=s['task_id'],step_id=s['step_id'],condition=cond,menu_seed=seed,subgroup=s['switch_subgroup'],candidate_mapping=mapping,reference_tools=s['reference_next_tool_set'],previous_tools=s['previous_tools'],seen_tools=s['unique_previous_tools'],panel='extension'))
    write_jobs(out/'extension200_top10.jsonl',jobs);dump(out/'extension_local_metadata.json',meta)
    group_by_task=collections.defaultdict(set)
    for s in chosen.values():group_by_task[s['task_id']].add(s['switch_subgroup'])
    dump(out/'expanded_panel.json',list(chosen.values()));dump(out/'extension_summary.json',dict(total_steps=len(chosen),total_tasks=len(group_by_task),extra_steps=len(extra),extra_jobs=len(jobs),subgroups=dict(counts),both_switch_types_tasks=sum({'switch_same_server','switch_across_servers'}<=x for x in group_by_task.values()),selection='task hash opposite-step first; original300 unchanged; quota fill prefers existing task IDs; no observed router outputs used'))

if __name__=='__main__':run()
