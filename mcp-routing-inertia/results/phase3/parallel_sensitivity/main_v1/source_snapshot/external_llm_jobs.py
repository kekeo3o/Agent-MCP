"""Freeze independent benchmark LLM panel without inspecting retrieval outcomes."""
import collections
import json
from .common import ROOT,load,dump
from .llm_jobs import h,write_jobs
from .dynamic_external import resource_size
from ..phase2.history import Tokens,components,render
from ..phase2.llm import compact_ids,menu_for,prompt_payload

def run():
    tasks=load(ROOT/'data/processed/phase3/dynamic/tasks.json');cfg=load(ROOT/'configs/phase2_llm_formal.json');resources=load(ROOT/'configs/phase3_external_dynamic_resource_bound.json')
    tok=Tokens(ROOT/'.cache/phase2/qwen_tokenizer.json');eligible=[];excluded=[]
    for task in tasks:
        for step,batch in enumerate(task['batches']):
            if step==0 or not all(c['successful'] for c in batch['calls']):continue
            history=task['batches'][:step];size,maximum=resource_size(history,resources)
            if size>resources['max_history_chars'] or maximum>resources['max_single_past_field_chars']:continue
            old={c['name'] for c in history[-1]['calls']};seen={c['name'] for b in history for c in b['calls']};refs={c['name'] for c in batch['calls']};mapping=task['mapping']
            group='repeat_tool' if refs&old else 'switch_same_server' if {mapping[t] for t in refs}&{mapping[t] for t in old} else 'switch_across_servers'
            eligible.append(dict(task=task,step_id=step,subgroup=group,previous_tools=sorted(old),seen_tools=sorted(seen),reference_tools=sorted(refs)))
    selected=[];used=set()
    for group,quota in [('switch_across_servers',40),('switch_same_server',40),('repeat_tool',20)]:
        count=0
        for row in sorted((x for x in eligible if x['subgroup']==group),key=lambda x:h(('dynamic-llm-frozen',x['task']['task_id'],x['step_id']))):
            task=row['task'];tid=task['task_id']
            if tid in used:continue
            native=dict(task_id=tid,enabled_tools=sorted(task['schemas']));ids=compact_ids(native['enabled_tools'],23,tid)
            values,_=components(task['batches'][:row['step_id']],cfg['llm']['budgets'],tok)
            generated=[];metadata=[];overflow=False
            for seed in [0,1]:
                menu,audit=menu_for(native,task['schemas'],ids,seed,tok,cfg)
                for condition,factor in [('G0_no_history','F000'),('G1_identity','F100'),('G2_arguments_observations','F011'),('G3_full_history','F111')]:
                    payload=prompt_payload(task['user_query'],render('',values,factor).strip(),menu,cfg);k=min(10,len(ids));messages=payload['messages']
                    messages[0]['content']=messages[0]['content'].replace('exactly five distinct IDs',f'exactly {k} distinct IDs')
                    # Conservative preselection bound; native worker also checks exact rendered tokens.
                    if sum(tok.n(m['content']) for m in messages)+256+128>8192:overflow=True
                    job=dict(messages=messages,allowed_ids=sorted(ids.values()),output_k=k,grammar=True,max_new_tokens=256);job['job_id']=h(job);generated.append(job)
                    metadata.append(dict(task_id=tid,step_id=row['step_id'],subgroup=group,condition=condition,menu_seed=seed,job_id=job['job_id'],candidate_mapping=ids,
                        reference_tools=row['reference_tools'],previous_tools=row['previous_tools'],seen_tools=row['seen_tools'],server_mapping=task['mapping'],source='DynamicMCPBench released successful next batch; alternatives not adjudicated'))
            if overflow:excluded.append(dict(task_id=tid,step_id=row['step_id'],reason='conservative_context_bound'));continue
            row.update(jobs=generated,metadata=metadata);selected.append(row);used.add(tid);count+=1
            if count==quota:break
        assert count==quota,(group,count)
    out=ROOT/'data/processed/phase3/dynamic_llm';out.mkdir(parents=True,exist_ok=True)
    jobs=[job for row in selected for job in row['jobs']];metadata=[m for row in selected for m in row['metadata']]
    write_jobs(out/'panel100_top10.jsonl',jobs);dump(out/'local_evaluation_metadata.json',metadata)
    dump(out/'panel_manifest.json',dict(tasks=len(used),steps=len(selected),evaluation_rows=len(jobs),subgroups=dict(collections.Counter(x['subgroup'] for x in selected)),
        selection='Fixed hash, one step per task;40cross40same20repeat; all menus retained; no observed router/model outcomes used',excluded=excluded,
        small_menus=sum(len(x['task']['schemas'])<=5 for x in selected),scope='Independent released recorded-world dataset; not live external server execution',
        protocol='Same4conditions2menuseeds,Top10uniqueIDgrammar asAtlas; same field/menu budgets; native prompt/token counts logged remotely'))
    return out
if __name__=='__main__':print(run())
