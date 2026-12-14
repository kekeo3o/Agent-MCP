"""Independently recompute hits from raw ID arrays and rebuild prefix-only inputs."""
import collections,json
import numpy as np
import pandas as pd
from .common import ROOT,DATA,RESULT,REPORT,load,dump,h,sha
from ..phase2.history import Tokens,components,render
from ..phase2.llm import compact_ids,menu_for,prompt_payload

def main():
 cfg=load(ROOT/'configs/phase4_frozen_v1.json');meta=load(DATA/'exp19/formal700_metadata.json');tasks={t['task_id']:t for t in load(ROOT/'data/processed/phase3/dynamic/tasks.json')};jobs={j['job_id']:j for j in map(json.loads,(DATA/'exp19/formal700_jobs.jsonl').read_text(encoding='utf8').splitlines())};tok=Tokens(ROOT/'.cache/phase2/qwen_tokenizer.json');oldcfg=load(ROOT/'configs/phase2_llm_formal.json');oldcfg['llm']['budgets']=cfg['history_budgets'];oldcfg['llm']['menu_token_budget']=cfg['menu_token_budget'];cache={};verified=0
 for m in meta:
  task=tasks[m['task_id']];index=m['step_id'];prior=task['batches'][:index];refs={c['name'] for c in task['batches'][index]['calls']};assert refs==set(m['reference_tools']);assert set(m['seen_tools'])=={c['name'] for b in prior for c in b['calls']};assert set(m['previous_tools'])=={c['name'] for c in prior[-1]['calls']};assert all(c['successful'] for c in task['batches'][index]['calls'])
  key=(m['task_id'],index)
  if key not in cache:cache[key]=components(prior,cfg['history_budgets'],tok)[0]
  values=cache[key];native=dict(task_id=task['task_id'],enabled_tools=sorted(task['schemas']));mapping=compact_ids(native['enabled_tools'],23,task['task_id']);assert mapping==m['candidate_mapping'];menu,_=menu_for(native,task['schemas'],mapping,m['menu_seed'],tok,oldcfg);factor={'E19-00':'F000','E19-10':'F100','E19-01':'F011','E19-11':'F111'}[m['condition']];payload=prompt_payload(task['user_query'],render('',values,factor).strip(),menu,oldcfg);k=min(10,len(mapping));payload['messages'][0]['content']=payload['messages'][0]['content'].replace('exactly five distinct IDs',f'exactly {k} distinct IDs');assert payload['messages']==jobs[m['job_id']]['messages'];verified+=1
 results=[]
 for model in cfg['models']:
  source=RESULT/'exp19'/model/'formal700_v1/raw_outputs.jsonl';raw={r['job_id']:r for r in map(json.loads,source.read_text(encoding='utf8').splitlines())};assert set(raw)==set(jobs);grouped=collections.defaultdict(lambda:collections.defaultdict(list))
  for m in meta:
   r=raw[m['job_id']];ranked=json.loads(r['raw_output'])['ranked_tool_ids'];assert len(ranked)==min(10,len(m['candidate_mapping']));assert len(set(ranked))==len(ranked);assert set(ranked)<=set(m['candidate_mapping'].values());refids={m['candidate_mapping'][t] for t in m['reference_tools']};hit=float(bool(set(ranked[:5])&refids));grouped[m['group']][m['condition']].append(hit)
  summary=pd.read_csv(RESULT/'exp19/analysis_v1/summary.csv')
  for group,conditions in grouped.items():
   effect=((np.mean(conditions['E19-10'])-np.mean(conditions['E19-00']))+(np.mean(conditions['E19-11'])-np.mean(conditions['E19-01'])))/2;r=summary[(summary.model==model)&(summary.group==group)&(summary.population=='all_attempts')].iloc[0];assert abs(effect-r['delta_hit@5'])<1e-12;results.append(dict(model=model,group=group,recomputed_identity_hit5_effect=float(effect)))
 dump(REPORT/'exp19_independent_recomputation.json',dict(status='passed',prefix_rebuilt_evaluation_rows=verified,unique_remote_inputs=len(jobs),task_labels_and_seen_sets_verified=True,recomputation='Raw native ID arrays -> target-ID set matching, independent of evaluate/pairs/bootstrap code',effects=results))
 print('Prefix rebuild and independent raw-hit recomputation PASSED',verified)
if __name__=='__main__':main()
