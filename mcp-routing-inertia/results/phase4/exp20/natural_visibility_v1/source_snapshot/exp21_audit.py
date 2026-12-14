"""Evidence-first audit of150actualPhaseIIItrials; observations are not causal labels."""
import collections,json,re,sys
from pathlib import Path
import pandas as pd
import numpy as np
from .common import ROOT,REPORT,load,dump,h,start,sha
from ..phase2.core import bootstrap
sys.path.insert(0,str(ROOT/'scripts'))
from phase3_native_protocol import parse_native_calls
from phase3_argument_protocol import decode_arguments
RUNS=['qwen17_public10_v1','qwen8b_public10_v2','qwen8b_native_public10_v3']
TAGS=['protocol_error','tool_schema_path_error','repetition_pattern','task_stop_or_omission','content_fidelity','budget_pressure','candidate_absence_observed','infrastructure','unknown_final_cause']
def lines(path):return [json.loads(line) for line in path.read_text(encoding='utf8').splitlines()] if path.exists() else []
def raw_text(row):
 return ((row.get('raw_response') or {}).get('choices') or [{}])[0].get('message',{}).get('content') or ''
def event(tag,turn,strength,evidence,path,causal='unknown'):
 return dict(tag=tag,turn=turn,evidence_strength=strength,causal_strength=causal,evidence=evidence,source_path=str(path.relative_to(ROOT)))
def verifier_exception_kind(stderr):
 if not stderr.strip():return 'none'
 if 'FileNotFoundError' in stderr and '/sandbox/' in stderr:return 'missing_task_artifact'
 if 'AssertionError' in stderr:return 'goal_assertion_failed'
 if any(kind in stderr for kind in ['ModuleNotFoundError','ImportError','PermissionError','SyntaxError','TimeoutExpired']):return 'infrastructure_exception'
 return 'unclassified_verifier_stderr'
def analyze_trial(folder,protocol):
 result=load(folder/'result.json');models=lines(folder/'model_outputs.jsonl');interactions=lines(folder/'interactions.jsonl');wire=lines(folder/'mcp_wire.jsonl');routers=lines(folder/'router.jsonl');events=[];missing=[]
 for name in ['model_outputs.jsonl','mcp_wire.jsonl','router.jsonl','full_tool_schemas.json','initial_file_hashes.json','final_state_manifest.json','verifier_stdout.log','verifier_stderr.log']:
  if not (folder/name).exists():missing.append(name)
 schemas=load(folder/'full_tool_schemas.json');known={t['name'] for t in schemas};menu_by_turn={r['turn']:set(r['selected']) for r in routers};lengths=0;drops=0;clipped=0;attempted=[]
 for record in models:
  turn=record['turn'];text=raw_text(record);source=folder/'model_outputs.jsonl';response=record.get('raw_response') or {};finish=(response.get('choices') or [{}])[0].get('finish_reason');lengths+=int(finish=='length');drops+=int(record.get('retained_interactions',0)<record.get('history_interactions',0));clipped+=int('[observation clipped]' in json.dumps(record.get('payload',{})))
  if record.get('error'):
   tag='protocol_error' if any(x in str(record['error']) for x in ['JSONDecodeError','decode','Expecting']) else 'infrastructure';events.append(event(tag,turn,'confirmed',str(record['error']),source))
  try:
   if protocol=='qwen8b_native_public10_v3':actions,_=parse_native_calls(text)
   else:
    action=json.loads(text)
    if not isinstance(action,dict):raise ValueError('Top-level action is not an object')
    if 'final' in action or 'retrieve' in action:actions=[]
    elif 'tool' in action:
     value=action.get('arguments');args,kind=decode_arguments(value) if protocol!='qwen17_public10_v1' else (value,'object' if isinstance(value,dict) else 'invalid')
     if not isinstance(args,dict):raise ValueError('Arguments do not satisfy actual controller contract')
     actions=[dict(name=action['tool'],arguments=args)]
    else:raise ValueError('Unrecognized action envelope')
   for action in actions:
    name=action['name'];attempted.append((turn,name))
    if name=='controller__retrieve_tools':continue
    if name not in known:events.append(event('protocol_error',turn,'confirmed','Attempted unknown qualified tool: '+str(name),source))
    elif name not in menu_by_turn.get(turn,known):events.append(event('candidate_absence_observed',turn,'confirmed','Attempted known tool absent from current menu: '+name+'; necessity unverified',source))
  except (ValueError,TypeError,KeyError) as exc:
   events.append(event('protocol_error',turn,'confirmed',repr(exc),source))
   if finish=='length':events.append(event('budget_pressure',turn,'confirmed','Output length termination coincides with incomplete/unparseable action; direct dispatch obstruction, not sole task-failure cause',source,'likely'))
  if finish=='length' or record.get('retained_interactions',0)<record.get('history_interactions',0) or '[observation clipped]' in json.dumps(record.get('payload',{})):
   events.append(event('budget_pressure',turn,'confirmed',f'length={finish=="length"}; retained/history={record.get("retained_interactions")}/{record.get("history_interactions")}; cap marker={"[observation clipped]" in json.dumps(record.get("payload",{}))}',source))
  if protocol=='qwen8b_native_public10_v3':
   pending=set()
   for message in record['payload']['messages']:
    if message['role']=='assistant' and message.get('tool_calls'):
     if pending:events.append(event('protocol_error',turn,'confirmed','New assistant tool batch before previous response IDs resolved',source))
     pending={c['id'] for c in message['tool_calls']}
    elif message['role']=='tool':
     if message.get('tool_call_id') not in pending:events.append(event('protocol_error',turn,'confirmed','Tool response lacks matching retained call ID',source))
     pending.discard(message.get('tool_call_id'))
   if pending:events.append(event('protocol_error',turn,'confirmed','Retained prompt splits tool-call/response batch',source))
 signatures=[];obs=[];failure_count=0
 for interaction in interactions:
  actual=interaction['actual_mcp_result'];error=bool(actual.get('isError'));failure_count+=int(error);text='\n'.join(c.get('text','') for c in actual.get('content',[]) if c.get('type')=='text')
  if error:events.append(event('tool_schema_path_error',interaction['turn'],'confirmed',text[:1200],folder/'interactions.jsonl'))
  signatures.append(h([interaction['tool'],interaction['arguments']]));obs.append(h(actual))
 repeat_count=len(signatures)-len(set(signatures));max_same_run=0
 for i in range(len(signatures)):
  run=1
  while i+run<len(signatures) and signatures[i+run]==signatures[i] and obs[i+run]==obs[i]:run+=1
  max_same_run=max(max_same_run,run)
  if run>=3:events.append(event('repetition_pattern',interactions[i]['turn'],'confirmed',f'{run} consecutive identical tool/arguments AND complete returned results; necessity unverified',folder/'interactions.jsonl','likely'))
 if repeat_count and max_same_run<3:events.append(event('repetition_pattern',interactions[0]['turn'] if interactions else 0,'confirmed',f'{repeat_count} repeated exact tool/argument signatures; legitimate retries not ruled out',folder/'interactions.jsonl'))
 stdout=(folder/'verifier_stdout.log').read_text(encoding='utf8') if (folder/'verifier_stdout.log').exists() else '';stderr=(folder/'verifier_stderr.log').read_text(encoding='utf8') if (folder/'verifier_stderr.log').exists() else ''
 if not result['official_task_success']:
  if re.search(r'not properly converted|content (?:is )?(?:incorrect|wrong)|content.*does not match|incorrect content|content mismatch',stdout,re.I):events.append(event('content_fidelity',len(models),'confirmed',stdout[-1800:],folder/'verifier_stdout.log','likely'))
  if result['stop_reason']=='model_final':events.append(event('task_stop_or_omission',len(models),'likely','Model stopped while official goal check failed; decomposition versus tool availability unresolved',folder/'verifier_stdout.log'))
  verifier_kind=verifier_exception_kind(stderr)
  if verifier_kind=='missing_task_artifact':events.append(event('task_stop_or_omission',len(models),'confirmed','Official checker attempted missing task artifact inside sandbox; not infrastructure failure: '+stderr.splitlines()[-1],folder/'verifier_stderr.log'))
  if verifier_kind=='infrastructure_exception':events.append(event('infrastructure',len(models),'confirmed',stderr[-1000:],folder/'verifier_stderr.log'))
  for error in result.get('execution_errors',[]):
   tag='protocol_error' if 'JSONDecodeError' in error else 'infrastructure'
   events.append(event(tag,len(models),'confirmed',error,folder/'result.json'))
  events.append(event('unknown_final_cause',len(models),'unknown','No independent causal adjudication; observed errors/patterns may overlap',folder/'result.json'))
 request_ids={r['message']['id'] for r in wire if r.get('direction')=='client_to_server' and isinstance(r.get('message'),dict) and r.get('message',{}).get('method')=='tools/call'}
 response_ids={r['message'].get('id') for r in wire if r.get('direction')=='server_to_client' and isinstance(r.get('message'),dict) and ('result' in r.get('message',{}) or 'error' in r.get('message',{}))}
 tags={e['tag'] for e in events};blockers=[e for e in events if e['tag'] in ['protocol_error','tool_schema_path_error','infrastructure','candidate_absence_observed']];first=min(blockers,key=lambda e:(e['turn'],TAGS.index(e['tag']))) if blockers else None
 row=dict(protocol=protocol,task_id=result['task_id'],condition=result['condition'],trial_id=result['trial_id'],official_task_success=result['official_task_success'],stop_reason=result['stop_reason'],model_generations=len(models),tool_calls_observed=len(interactions),tool_errors_observed=failure_count,exact_repeats=repeat_count,max_identical_call_result_run=max_same_run,length_outputs=lengths,context_drop_turns=drops,clipped_observation_turns=clipped,verifier_exception_kind=verifier_exception_kind(stderr),first_observed_blocker=first['tag'] if first else 'unknown',first_blocker_turn=first['turn'] if first else None,first_blocker_evidence_strength=first['evidence_strength'] if first else 'unknown',final_causal_attribution='unknown',wire_call_requests=len(request_ids),wire_call_responses=sum(i in response_ids for i in request_ids),local_final_state_available=(folder/'final_state_manifest.json').exists(),missing_files_json=json.dumps(missing),raw_trial=str(folder.relative_to(ROOT)),**{tag:int(tag in tags) for tag in TAGS})
 return row,events,dict(result=result,models=models,interactions=interactions,stdout=stdout,stderr=stderr,source_hashes={f.name:sha(f) for f in folder.iterdir() if f.is_file()})

def run(name='raw150_v2'):
 cfg=load(ROOT/'configs/phase4_frozen_v1.json');out=start('exp21_audit',name,cfg);rows=[];events=[];cases={}
 for protocol in RUNS:
  folders=sorted((ROOT/'results/phase3/exp17'/protocol/'trials').iterdir());assert len(folders)==50
  for folder in folders:
   row,ev,raw=analyze_trial(folder,protocol);rows.append(row);events.extend([dict(protocol=protocol,task_id=row['task_id'],condition=row['condition'],trial_id=row['trial_id'],**e) for e in ev]);cases[(protocol,row['trial_id'])]=(row,ev,raw)
 frame=pd.DataFrame(rows);frame.to_csv(out/'failure_audit.csv',index=False);frame.to_parquet(out/'per_sample_results.parquet',index=False);pd.DataFrame(events).to_parquet(out/'evidence_events.parquet',index=False);summary=[];ci=[]
 for (protocol,condition),group in frame.groupby(['protocol','condition']):
  for tag in TAGS:
   result=dict(protocol=protocol,condition=condition,tag=tag,n_trials=len(group),n_tasks=group.task_id.nunique(),count=int(group[tag].sum()),rate=float(group[tag].mean()));summary.append(result)
   ci.append(dict(protocol=protocol,condition=condition,metric=tag,**bootstrap(group[tag].to_numpy(dtype=float),group.task_id.to_numpy(),cfg['bootstrap_repeats'],cfg['seed'])))
 pd.DataFrame(summary).to_csv(out/'summary.csv',index=False);pd.DataFrame(summary).to_csv(out/'failure_aggregate.csv',index=False);pd.DataFrame(ci).to_csv(out/'bootstrap_ci.csv',index=False)
 dump(out/'metrics.json',dict(status='completed',trials=len(frame),protocols=len(RUNS),independent_tasks=frame.task_id.nunique(),official_successes=int(frame.official_task_success.sum()),missing_final_state_trials=int((~frame.local_final_state_available).sum()),wire_call_count_mismatches=int((frame.wire_call_requests!=frame.tool_calls_observed).sum()),evidence='Automated evidence extraction, not independent human causal attribution. All150trialsreadincluding7successes;smokesexcluded.'))
 selections=[];seen=set()
 # Evidence categories, not a prevalence sample. Include successes, negative and unknown attribution.
 categories=[('v2_parse_or_protocol',lambda r:r['protocol']=='qwen8b_public10_v2' and any(e['tag']=='protocol_error' for e in cases[(r['protocol'],r['trial_id'])][1])),('v3_content',lambda r:r['protocol']=='qwen8b_native_public10_v3' and r['content_fidelity']),('output_budget',lambda r:r['length_outputs']>0),('repeat',lambda r:r['max_identical_call_result_run']>=3),('tool_schema',lambda r:r['tool_errors_observed']>0),('success',lambda r:r['official_task_success']),('unknown',lambda r:not r['official_task_success'] and not r['tool_errors_observed'] and not r['protocol_error'])]
 for label,test in categories:
  count=0
  for row in rows:
   key=(row['protocol'],row['trial_id'])
   if key in seen or not test(row):continue
   selections.append((label,key));seen.add(key);count+=1
   if count==2:break
 case_out=out/'cases';case_out.mkdir();index=[]
 for i,(label,key) in enumerate(selections,1):
  row,ev,raw=cases[key];payload=dict(category=label,audit=row,events=ev,official_verifier_stdout=raw['stdout'],official_verifier_stderr=raw['stderr'],source_hashes=raw['source_hashes'],model_excerpt=[dict(turn=r['turn'],raw_response=r.get('raw_response'),error=r.get('error')) for r in raw['models'][:2]],actual_interactions=raw['interactions'][:3],independent_human_adjudication=False)
  dump(case_out/f'case_{i:03d}.json',payload);index.append(dict(case_id=i,category=label,protocol=row['protocol'],task_id=row['task_id'],condition=row['condition'],raw_trial=row['raw_trial']))
 dump(out/'case_index.json',index);(out/'execution.log').open('a').write('Read actual150trialfiles and generated evidence audit; no model calls or state changes.\n');print(out)
 return out
if __name__=='__main__':run()
