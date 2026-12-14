"""L0 only: reconstruct genuine frozen rankings and same-budget Oracle menus."""
import collections,json,math
import numpy as np
import pandas as pd
from .common import ROOT,DATA,load,dump,start,h,sha
from ..phase2.core import bootstrap

def category(b,a):return 'exit' if b and not a else 'gain' if a and not b else 'stable_hit' if a else 'stable_miss'

def records(base,hist,background,scope,router,seed=0):
 mapping=base['mapping'];refs=set(base['reference_tools']);target_servers={mapping[t] for t in refs};old_servers={mapping[t] for t in base['previous_tools']};group='repeat' if refs&set(base['previous_tools']) else 'same' if old_servers&target_servers else 'cross'
 for k in [3,5,10]:
  before=base['ranking'][:k];after=hist['ranking'][:k];b=bool(refs&set(before));a=bool(refs&set(after));bs=bool(target_servers&{mapping[t] for t in before});ass=bool(target_servers&{mapping[t] for t in after})
  yield dict(task_id=base['task_id'],step_id=base['step_id'],router=router,scope=scope,background=background,menu_seed=seed,k=k,effective_k=min(k,len(mapping)),group=group,tool_category=category(b,a),server_category=category(bs,ass),base_hit=float(b),identity_hit=float(a),delta_hit=float(a)-b,exit=float(b and not a),gain=float(a and not b),base_server_hit=float(bs),identity_server_hit=float(ass),delta_server_hit=float(ass)-bs,server_exit=float(bs and not ass),server_gain=float(ass and not bs))

def natural():
 cfg=load(ROOT/'configs/phase4_frozen_v1.json');out=start('exp20','natural_visibility_v1',cfg);source=ROOT/'results/phase3/exp16_dynamic/main_v3_resource_bound/raw_rankings.jsonl';tasks={t['task_id']:t for t in load(ROOT/'data/processed/phase3/dynamic/tasks.json')};pending={};rows=[];candidates=[];counter=0
 for line in source.open(encoding='utf8'):
  r=json.loads(line);condition=r['condition']
  if condition not in ['F000','F100','F011','F111']:continue
  key=(r['task_id'],r['step_id'],r['router']);bucket=pending.setdefault(key,{});assert condition not in bucket;bucket[condition]={k:v for k,v in r.items() if k not in ['actual_input','scores','input_tokens']}
  if len(bucket)<4:continue
  del pending[key];counter+=1
  for background,b,a in [('no_AO','F000','F100'),('AO','F011','F111')]:
   current=list(records(bucket[b],bucket[a],background,'natural_retained_dynamic',r['router']));rows.extend(current);five=next(x for x in current if x['k']==5)
   if len(r['mapping'])>=5:candidates.append(dict(**five,base=bucket[b],hist=bucket[a]))
  if counter%3000==0:print('Read actual natural rank pairs',counter,flush=True)
 assert not pending;f=pd.DataFrame(rows);assert f[['task_id','step_id']].drop_duplicates().shape[0]==7855
 f.to_csv(out/'candidate_population.csv',index=False);f.to_parquet(out/'per_sample_results.parquet',index=False);summaries=[];cis=[]
 metrics=['base_hit','identity_hit','delta_hit','exit','gain','base_server_hit','identity_server_hit','delta_server_hit','server_exit','server_gain']
 avg=f.groupby(['task_id','step_id','router','group','k'])[metrics].mean().reset_index()
 for (router,group,k),g in avg.groupby(['router','group','k']):
  summaries.append(dict(router=router,group=group,k=int(k),steps=len(g),tasks=g.task_id.nunique(),**g[metrics].mean().to_dict()))
  for metric in ['delta_hit','exit','gain','delta_server_hit','server_exit','server_gain']:cis.append(dict(router=router,group=group,k=int(k),metric=metric,**bootstrap(g[metric],g.task_id,cfg['bootstrap_repeats'],cfg['seed'])))
 pd.DataFrame(summaries).to_csv(out/'summary.csv',index=False);pd.DataFrame(cis).to_csv(out/'bootstrap_ci.csv',index=False)
 # Every category sampled by frozen task/state hashes; no executor results exist here.
 selected=[]
 for router in ['bm25','bge','hybrid']:
  used=set()
  for cat,quota in [('exit',30),('gain',10),('stable_hit',10),('stable_miss',10)]:
   eligible=sorted((x for x in candidates if x['router']==router and x['tool_category']==cat),key=lambda x:h([cfg['seed'],x['task_id'],x['step_id'],x['background']]))
   count=0
   for state in eligible:
    if state['task_id'] in used:continue
    selected.append(state);used.add(state['task_id']);count+=1
    if count==quota:break
 menurows=[];audits=[];panel=[]
 for state in selected:
  task=tasks[state['task_id']];schema=task['schemas'];base=state['base'];hist=state['hist'];B=hist['ranking'][:5];E=base['ranking'][:5];refs=sorted(base['reference_tools']);oldservers={base['mapping'][t] for t in base['previous_tools']};sid=h([state['task_id'],state['step_id'],state['router'],state['background']]);C=list(B);D=list(B);random_controls={};inserted=None;replacement=None;slot=None
  if state['tool_category']=='exit':
   inserted=next(t for t in base['ranking'] if t in refs);slot=4;C[slot]=inserted
   allowed=[t for t in base['ranking'] if t not in B and t not in refs];rank={t:i for i,t in enumerate(base['ranking'])};length=lambda t:len(schema[t].get('description') or '')
   def distance(t):return abs(rank[t]-rank[inserted])/len(rank)+abs(math.log1p(length(t))-math.log1p(length(inserted)))+int((base['mapping'][t] in oldservers)!=(base['mapping'][inserted] in oldservers))
   if allowed:
    replacement=min(allowed,key=lambda t:(distance(t),h([cfg['seed'],t])));D[slot]=replacement
    for seed in [0,1,2]:
     alternative=min(allowed,key=lambda t:h([seed,sid,t]));random_controls[str(seed)]=B[:slot]+[alternative]
   else:D=None
  # Stable controls use an explicit no-op, never reinsert a present label.
  menus=dict(A=list(base['ranking']),B=B,C=C,D=D,E=E,random_matched_controls=random_controls)
  assert len(C)==len(B)==5 and (D is None or len(D)==5)
  if inserted:assert [i for i,(b,c) in enumerate(zip(B,C)) if b!=c]==[slot]
  entry={k:v for k,v in state.items() if k not in ['base','hist']};entry.update(state_id=sid,labels_only_for_oracle_and_evaluation=True,prefix_end_exclusive=state['step_id'],source_trace_id=task['source_trace_id'],reference_tools=refs,full_schema_sha256=h(schema),prefix_sha256=h(task['batches'][:state['step_id']]),menus=menus,oracle_inserted=inserted,matched_inserted=replacement,slot=slot,stable_control_noop=inserted is None)
  panel.append(entry);menurows.append(dict(state_id=sid,menus=menus,full_schemas=schema))
  audits.append(dict(state_id=sid,task_id=state['task_id'],step_id=state['step_id'],router=state['router'],tool_category=state['tool_category'],usefulness='plausible',evidence='Successful recorded next-call batch; no live backend or independently verified subgoal',alternative_paths='unknown',replaced_tool_necessity='unknown' if slot is not None else 'not_applicable',independent_human_review=False,highest_evidence_level='L0'))
 dump(out/'rescue_panel_manifest.json',dict(selection='Fixed hash, up to30 Exit tasks and10 each Gain/StableHit/StableMiss perrouter, disjoint tasks withinrouter; no executor filtering',states=panel))
 (out/'candidate_menu_diffs.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=True)+'\n' for r in menurows),encoding='utf8');pd.DataFrame(audits).to_csv(out/'alternative_path_audit.csv',index=False)
 dump(out/'metrics.json',dict(status='completed',highest_evidence_level='L0',retained_natural_steps=7855,natural_tasks=f.task_id.nunique(),paired_rows=len(f),rescue_states=len(panel),rescue_tasks=len({s['task_id'] for s in panel}),source_sha256=sha(source),backgrounds=['F000->F100','F011->F111'],scope='Natural distribution of previously retained benchmark rows, not all raw tasks; original exclusions unchanged. Natural vs enriched Exp19 must stay separate.',oracle='Reference labels used for diagnostic C construction and excluding annotated refs from D; no labels affect ordinary B/E. Alternatives unverified. No executor calls or causal task success claims.'))
 (out/'execution.log').open('a').write('Completed real recorded-rank population and fixed-K menu construction; L0 only.\n');print(out);return out
if __name__=='__main__':natural()
