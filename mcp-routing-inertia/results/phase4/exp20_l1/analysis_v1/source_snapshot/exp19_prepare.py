"""Select new task-level panels without access to old retrieval outcomes."""
import collections,json,math
from statistics import NormalDist
from .common import ROOT,DATA,REPORT,load,dump,h,sha
from ..phase2.history import Tokens,components,render
from ..phase2.llm import compact_ids,menu_for,prompt_payload
GROUPS=['cross','same','repeat']
def catalog():
 cfg=load(ROOT/'configs/phase4_frozen_v1.json');tasks=load(ROOT/'data/processed/phase3/dynamic/tasks.json');pilot={r['task_id'] for r in load(ROOT/'data/processed/phase3/dynamic_llm/local_evaluation_metadata.json')};rows=[]
 for task in tasks:
  if task['task_id'] in pilot:continue
  total=0;maximum=0;seen=set()
  for i,batch in enumerate(task['batches']):
   if i and all(c['successful'] for c in batch['calls']) and total<=cfg['max_history_chars'] and maximum<=cfg['max_single_past_field_chars']:
    old={c['name'] for c in task['batches'][i-1]['calls']};refs={c['name'] for c in batch['calls']};mapping=task['mapping'];group='repeat' if refs&old else 'same' if {mapping[t] for t in refs}&{mapping[t] for t in old} else 'cross'
    rows.append(dict(task_id=task['task_id'],step_id=i,group=group,reference_tools=sorted(refs),previous_tools=sorted(old),seen_tools=sorted(seen)))
   for call in batch['calls']:
    for key in ['arguments','observation']:
     n=len(json.dumps(call[key],ensure_ascii=False,separators=(',',':')));total+=n;maximum=max(maximum,n)
    seen.add(call['name'])
 return cfg,{t['task_id']:t for t in tasks},pilot,rows

def run():
 cfg,tasks,pilot,rows=catalog();out=DATA/'exp19';assert not out.exists();out.mkdir(parents=True)
 by=collections.defaultdict(lambda:collections.defaultdict(list))
 for row in rows:by[row['group']][row['task_id']].append(row)
 def ordered(ids,salt):return sorted(ids,key=lambda tid:h([cfg['seed'],salt,tid]))
 def pick(group,tid):return min(by[group][tid],key=lambda r:h([cfg['seed'],'step',r['task_id'],r['step_id']]))
 dev=[];used=set()
 for group in GROUPS:
  for tid in ordered(set(by[group])-used,'dev-'+group)[:cfg['dev_group_quotas'][group]]:dev.append(pick(group,tid));used.add(tid)
 paired_ids=ordered((set(by['cross'])&set(by['same']))-used,'paired-cross-same')[:cfg['paired_same_tasks']];assert len(paired_ids)==cfg['paired_same_tasks']
 cross_ids=paired_ids+ordered(set(by['cross'])-used-set(paired_ids),'remaining-cross')[:cfg['cross_tasks']-len(paired_ids)]
 assert len(cross_ids)>=cfg['minimum_cross_tasks']
 formal=[pick('cross',tid) for tid in cross_ids]+[pick('same',tid) for tid in paired_ids]
 formal.extend(pick('repeat',tid) for tid in ordered(set(by['repeat'])-used,'formal-repeat')[:cfg['repeat_tasks']])
 assert not used&{r['task_id'] for r in formal} and not pilot&{r['task_id'] for r in formal+dev}
 tok=Tokens(ROOT/'.cache/phase2/qwen_tokenizer.json');oldcfg=load(ROOT/'configs/phase2_llm_formal.json');oldcfg['llm']['budgets']=cfg['history_budgets'];oldcfg['llm']['menu_token_budget']=cfg['menu_token_budget'];audits=[]
 for panel,selected in [('dev20',dev),('formal700',formal)]:
  jobs=[];meta=[]
  for row in selected:
   task=tasks[row['task_id']];native=dict(task_id=task['task_id'],enabled_tools=sorted(task['schemas']));mapping=compact_ids(native['enabled_tools'],23,task['task_id'])
   values,audit=components(task['batches'][:row['step_id']],cfg['history_budgets'],tok)
   for seed in cfg['menu_seeds']:
    menu,menuaudit=menu_for(native,task['schemas'],mapping,seed,tok,oldcfg)
    for condition,factor in [('E19-00','F000'),('E19-10','F100'),('E19-01','F011'),('E19-11','F111')]:
     payload=prompt_payload(task['user_query'],render('',values,factor).strip(),menu,oldcfg);k=min(cfg['output_k'],len(mapping));messages=payload['messages'];messages[0]['content']=messages[0]['content'].replace('exactly five distinct IDs',f'exactly {k} distinct IDs')
     job=dict(messages=messages,allowed_ids=sorted(mapping.values()),output_k=k,grammar=True,max_new_tokens=cfg['max_new_tokens']);job['job_id']=h(job);jobs.append(job)
     meta.append(dict(**row,condition=condition,menu_seed=seed,job_id=job['job_id'],candidate_mapping=mapping,server_mapping=task['mapping'],history_length=row['step_id'],full_schema_sha256=h(task['schemas']),panel=panel))
     audits.append(dict(task_id=task['task_id'],step_id=row['step_id'],panel=panel,condition=condition,menu_seed=seed,history_fields=audit,AO_sha256=h({f:values[f] for f in ['A','O']}),menu_sha256=h(menu),query_sha256=h(task['user_query']),conservative_input_tokens=sum(tok.n(m['content']) for m in messages)+128,menu_field_audit=menuaudit))
   print('prepared',panel,row['task_id'],row['step_id'],flush=True)
  (out/(panel+'_jobs.jsonl')).write_text(''.join(json.dumps(j,ensure_ascii=True)+'\n' for j in jobs),encoding='utf8');dump(out/(panel+'_metadata.json'),meta);dump(out/(panel+'_samples.json'),selected)
  dump(out/(panel+'_manifest.json'),dict(steps=len(selected),tasks=len({r['task_id'] for r in selected}),group_steps=dict(collections.Counter(r['group'] for r in selected)),group_tasks={g:len({r['task_id'] for r in selected if r['group']==g}) for g in GROUPS},evaluation_rows=len(jobs),unique_payloads=len({j['job_id'] for j in jobs}),jobs_sha256=sha(out/(panel+'_jobs.jsonl'))))
 dump(out/'input_audit.json',audits);dump(out/'population.json',dict(eligible_steps=dict(collections.Counter(r['group'] for r in rows)),eligible_tasks={g:len(by[g]) for g in GROUPS},old_pilot_tasks=sorted(pilot),dev_tasks=sorted(used),paired_cross_same_tasks=paired_ids,selection='Fixed task/step hashes; Cross stratified to guarantee200pairedSame tasks; oneStep/task/group; no ranking/hit/inertia data read; enriched panel not natural population.'))
 import pandas as pd
 prior=pd.read_parquet(ROOT/'results/phase3/exp16/qwen3_8b/dynamic100_analysis/per_sample_results.parquet');sd=float(prior[prior.subgroup=='switch_across_servers']['delta_hit@5'].std(ddof=1));n=len(cross_ids);z=NormalDist().inv_cdf(1-.05/8/2);power_n=math.ceil(((z+NormalDist().inv_cdf(.8))*sd/.03)**2)
 dump(REPORT/'exp19_precision_plan.json',dict(pilot_cross_tasks=40,pilot_sd=sd,planned_cross_tasks=n,approx_unadjusted95_halfwidth=1.96*sd/math.sqrt(n),approx80percent_power_tasks_for3pp_bonferroni8=power_n,note='Pilot variance uncertain;400tasksdoesnotguarantee80percentpowerfor3pp.Nooutcome-basedexpansion.Noabsenceclaimfromnonsignificance.'))
 return out
if __name__=='__main__':print(run())
