"""Profile real downloaded external traces; do not invent missing menus/labels."""
import collections
import json
import logging
import pandas as pd
from .common import ROOT,CFG,load,dump,start,finish

def run(cfg,name):
    out=start('exp16',name,cfg);root=ROOT/'data/raw/phase3/mcpmark_logs';rows=[];tasks=[];tools=set();invalid=[]
    for p in sorted(root.glob('*/messages.json')):
        messages=load(p);meta=load(p.parent/'meta.json');query=next((m.get('content') for m in messages if m.get('role')=='user'),None)
        outputs={m['call_id']:m.get('output') for m in messages if m.get('type')=='function_call_output'}
        calls=[m for m in messages if m.get('type')=='function_call'];prev=None;sequence=[]
        for i,c in enumerate(calls):
            raw=c.get('arguments');parsed=None;error=None
            try:parsed=json.loads(raw) if isinstance(raw,str) and raw.strip() else {} if not raw else raw
            except ValueError:error='invalid_argument_json'
            server=meta.get('mcp');group='initial' if prev is None else 'repeat_tool' if c['name']==prev else 'switch_same_server'
            rows.append(dict(task_id=p.parent.name,call_index=i,user_query=query,tool_name=c['name'],tool_call_id=c.get('call_id'),arguments_raw=raw,arguments_json=json.dumps(parsed,ensure_ascii=False),observation=outputs.get(c.get('call_id')),server_id=server,subgroup=group,provider_reported_success=(meta.get('execution_result') or {}).get('success'),argument_error=error,reference_scope='provider-generated historical execution; not official gold routing labels',batch_boundary='not assumed; call-order profiling only'))
            prev=c['name'];sequence.append(c['name']);tools.add(c['name'])
        tasks.append(dict(task_id=p.parent.name,source_model=meta.get('model_name'),server=meta.get('mcp'),calls=len(calls),provider_reported_success=(meta.get('execution_result') or {}).get('success'),has_query=query is not None,has_tool_definitions=any('tools' in m for m in messages),missing_results=sum(c.get('call_id') not in outputs for c in calls),tool_sequence=sequence))
    f=pd.DataFrame(rows);t=pd.DataFrame(tasks);t.to_parquet(out/'task_profile.parquet',index=False)
    summary=f.groupby('subgroup').agg(calls=('call_index','size'),tasks=('task_id','nunique')).reset_index()
    metrics=dict(status='completed_profiling_only',source_revision=load(ROOT/'data/metadata/phase3/external/mcpmark_logs_info.json')['sha'],source_release='mcpmark-v1-0905 / claude-opus-4-1__filesystem / run-1',tasks=len(t),calls=len(f),unique_called_tools=len(tools),tool_names=sorted(tools),provider_reported_success_tasks=int(t.provider_reported_success.sum()),cross_server_steps=0,server_groups=sorted(set(t.server)),missing_observations=int(f.observation.isna().sum()),has_candidate_tool_definitions=bool(t.has_tool_definitions.any()),scientific_status='Independent task source inspected; cross-server hypothesis cannot be tested on this single-server slice. Historical provider successes not reverified or current Verified TSR. No routing ground truth invented.')
    finish(out,f,summary,pd.DataFrame(columns=['metric','effect','ci_low','ci_high','n_tasks']),metrics)
    print(json.dumps(metrics,ensure_ascii=False),flush=True)

if __name__=='__main__':run(load(CFG),'historical_filesystem_v1')
