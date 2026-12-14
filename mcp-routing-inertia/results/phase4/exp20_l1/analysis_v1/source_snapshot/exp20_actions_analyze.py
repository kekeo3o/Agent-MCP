"""Structural native-call evaluation; never interprets matching as live progress."""
import collections,json,sys
import numpy as np
import pandas as pd
from jsonschema.validators import validator_for
from referencing import Registry
from referencing.exceptions import NoSuchResource
from .common import ROOT,DATA,RESULT,REPORT,load,dump,start,sha,h
from ..phase2.core import bootstrap,holm
sys.path.insert(0,str(ROOT/'scripts'))
from phase3_native_protocol import parse_native_calls
def offline(uri):raise NoSuchResource(ref=uri)
def run():
 cfg=load(ROOT/'configs/phase4_frozen_v1.json');out=start('exp20_l1','analysis_v1',cfg);source=RESULT/'exp20_l1/native8b_v1';assert load(source/'completion.json')['status']=='completed';audit=load(source/'input_audit.json');metadata=load(DATA/'exp20_l1/metadata.json');excluded=set(audit['excluded_state_ids']);by=collections.defaultdict(collections.deque);raw=[]
 for path in sorted(source.glob('worker*/raw_outputs.jsonl')):
  for line in path.read_text(encoding='utf8').splitlines():
   r=json.loads(line);by[r['job_id']].append(r);raw.append(r)
 (out/'raw_executor_outputs.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=True)+'\n' for r in raw),encoding='utf8');rows=[]
 for m in metadata:
  if m['state_id'] in excluded:continue
  r=by[m['job_id']].popleft();assert h(r['payload'])==m['job_id'];schemas={x['function']['name']:x['function']['parameters'] for x in r['payload']['tools']};assert set(schemas)==set(m['menu']);text=r.get('raw_response',{}).get('choices',[{}])[0].get('message',{}).get('content','');actions=[];reasons=[]
  try:actions,_=parse_native_calls(text)
  except (ValueError,TypeError,KeyError) as e:reasons.append('native_parse:'+repr(e))
  if r.get('error'):reasons.append('inference:'+str(r['error']))
  names=[x['name'] for x in actions];known=bool(actions) and all(n in schemas for n in names);schema_valid=known
  for action in actions:
   if action['name'] not in schemas:reasons.append('unknown_or_absent_tool:'+action['name']);continue
   schema=schemas[action['name']]
   try:
    errors=list(validator_for(schema)(schema,registry=Registry(retrieve=offline)).iter_errors(action['arguments']))
    if errors:schema_valid=False;reasons.extend('schema:'+e.message for e in errors[:3])
   except Exception as e:schema_valid=False;reasons.append('schema_validation_unresolved:'+repr(e))
  refs=set(m['reference_tools']);row=dict(**m,tool_call_emitted=bool(actions),known_menu_tools=known,schema_valid=schema_valid,reference_match=bool(set(names)&refs) and known,legal_reference_match=bool(set(names)&refs) and schema_valid,number_of_actions=len(actions),actions_json=json.dumps(actions,ensure_ascii=False),raw_text=text,reasons_json=json.dumps(reasons),inference_error=bool(r.get('error')),latency_seconds=r['latency_seconds'],prompt_tokens=r.get('raw_response',{}).get('usage',{}).get('prompt_tokens'),completion_tokens=r.get('raw_response',{}).get('usage',{}).get('completion_tokens'),actual_execution=False,progress_verified=False,alternative_path_validity='unknown')
  rows.append(row)
 assert all(not q for q in by.values());f=pd.DataFrame(rows);assert len(f)==len(raw);f.to_parquet(out/'per_sample_results.parquet',index=False);summary=[];cis=[]
 metrics=['tool_call_emitted','known_menu_tools','schema_valid','reference_match','legal_reference_match','inference_error']
 for (cat,condition),g in f.groupby(['tool_category','condition']):summary.append(dict(tool_category=cat,condition=condition,states=g.state_id.nunique(),tasks=g.task_id.nunique(),attempts=len(g),**g[metrics].mean().to_dict(),latency_median=g.latency_seconds.median()))
 pairs=[]
 for cat,g in f.groupby('tool_category'):
  for metric in ['reference_match','legal_reference_match']:
   wide=g.pivot(index=['task_id','state_id'],columns='condition',values=metric).astype(float)
   for high,low in [('C','B'),('C','D'),('B','E')]:
    difference=wide[high]-wide[low];entry=dict(tool_category=cat,metric=metric,contrast=high+'-'+low,**bootstrap(difference.to_numpy(float),wide.index.get_level_values('task_id').to_numpy(),cfg['bootstrap_repeats'],cfg['seed']));cis.append(entry)
    for (tid,sid),value in difference.items():pairs.append(dict(task_id=tid,state_id=sid,tool_category=cat,metric=metric,contrast=high+'-'+low,difference=value))
 pd.DataFrame(summary).to_csv(out/'summary.csv',index=False);ci=pd.DataFrame(cis);ci.to_csv(out/'bootstrap_ci.csv',index=False);pd.DataFrame(pairs).to_csv(out/'paired_differences.csv',index=False);primary=ci[(ci.tool_category=='exit')&(ci.metric=='legal_reference_match')].copy();primary['family']='exploratory_L1_three';holm(primary).to_csv(out/'exploratory_holm.csv',index=False)
 dump(out/'metrics.json',dict(status='completed',highest_evidence_level='L1',model='Qwen/Qwen3-8B',executor_qualified_for_execution=False,planned_states=60,context_excluded_states=len(excluded),retained_states=f.state_id.nunique(),retained_tasks=f.task_id.nunique(),evaluation_attempts=len(f),unique_payloads=f.job_id.nunique(),actual_mcp_calls=0,task_success_measured=False,schema='Offline jsonschema structural check, external references disabled; semantic parameters and alternatives unknown',cache='Identical payloads were actually generated repeatedly within their worker; not counted as independent tasks. Raw repeats retained.',gating='L2/L3 and formal live routing remain blocked by failed AllTools gate. L1 is offline diagnostic, no rescue-progress claim.'))
 (out/'execution.log').open('a').write('Completed raw native next-action structural/reference analysis; no live tools dispatched.\n');print(out);return out
if __name__=='__main__':run()
