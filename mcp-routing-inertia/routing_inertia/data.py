"""Strict batch parser: sample i can access batches[:i] only."""
import collections
import json
import re
import pandas as pd
from .common import RAW, PROCESSED, ROOT, dump, load, split, distribution

def server_map():
    servers={}; server=None
    for line in (RAW/'schema__mcp-atlas-tools.txt').read_text(encoding='utf-8').splitlines():
        if re.match(r'^.+ \(\d+ tools?\):$',line): server=line.split(' (')[0]
        elif line.startswith('- '): servers[line[2:]]=server
    return servers

def parse_trajectory(messages,enabled):
    if not isinstance(messages,list): raise ValueError('trajectory_not_list')
    batches=[]; pending=None; seen_ids=set(); assistants=[]
    for mi,m in enumerate(messages):
        if m.get('role')=='assistant':
            if pending: raise ValueError('assistant_before_batch_completed')
            assistants.append({'message_index':mi,'content':m.get('content')})
            calls=m.get('tool_calls') or []
            if not calls: continue
            pending={'message_index':mi,'assistant_content':m.get('content'),'calls':[]}
            for c in calls:
                cid=c['id']; fn=c['function']; name=fn['name']
                if cid in seen_ids: raise ValueError('duplicate_call_id')
                if name not in enabled: raise ValueError('called_tool_not_enabled:'+name)
                args=fn['arguments']
                if isinstance(args,str): args=json.loads(args)
                if not isinstance(args,dict): raise ValueError('arguments_not_object')
                seen_ids.add(cid)
                pending['calls'].append(dict(id=cid,name=name,arguments=args,arguments_raw=fn['arguments']))
        elif m.get('role')=='tool':
            if not pending: raise ValueError('orphan_tool_result')
            matches=[c for c in pending['calls'] if c['id']==m.get('tool_call_id')]
            if len(matches)!=1 or 'observation' in matches[0]: raise ValueError('unmatched_or_duplicate_result')
            matches[0]['observation']=m.get('content'); matches[0]['result_message_index']=mi
            if all('observation' in c for c in pending['calls']):
                batches.append(pending); pending=None
        else: raise ValueError('unexpected_message_role:'+str(m.get('role')))
    if pending: raise ValueError('incomplete_final_batch')
    if not batches: raise ValueError('no_tool_batches')
    return batches,assistants

def classify(targets,history,servers):
    old={c['name'] for b in history for c in b['calls']}
    prev={c['name'] for c in history[-1]['calls']} if history else set()
    target=set(targets)
    group='initial' if not prev else ('repeat' if target<=prev else ('switch' if target.isdisjoint(prev) else 'mixed'))
    # Historical catalog misses some benchmark tools. Keep their explicit server prefix,
    # rather than merging every unmatched server into one None category.
    ps={servers.get(x,x.split('_',1)[0]) for x in prev}; ts={servers.get(x,x.split('_',1)[0]) for x in target}
    sub='initial' if not prev else ('repeat_tool' if group=='repeat' else ('mixed' if group=='mixed' else ('switch_same_server' if ts<=ps else ('switch_across_servers' if ts.isdisjoint(ps) else 'mixed_servers'))))
    streak=0
    for b in reversed(history):
        if {c['name'] for c in b['calls']}==prev: streak+=1
        else: break
    return dict(group=group,switch_subgroup=sub,tool_switch=group=='switch',server_switch=bool(prev and ts.isdisjoint(ps)),previous_tools=sorted(prev),previous_tool=next(iter(prev)) if len(prev)==1 else None,unique_previous_tools=sorted(old),reference_tool_seen_before=bool(target&old),all_reference_tools_seen_before=target<=old,unseen_target=bool(target-old),revisit=bool((target&old)-prev),previous_tool_count=sum(c['name'] in prev for b in history for c in b['calls']),previous_streak=streak)

def atlas(out_dir=None):
    out_dir=out_dir or ROOT/'results/exp0'
    frame=pd.read_parquet(RAW/'atlas__MCP-Atlas.parquet')
    schemas={x['name']:x for x in load(RAW/'schema__list-tools.json')}
    servers=server_map(); tasks={}; samples=[]; excluded=[]; calls=[]; menus=[]; all_enabled=set()
    for r in frame.to_dict('records'):
        try:
            original_enabled=json.loads(r['ENABLED_TOOLS'])
            if not isinstance(original_enabled,list): raise ValueError('enabled_tools_not_list')
            enabled=[x['name'] if isinstance(x,dict) else x for x in original_enabled]
            if not all(isinstance(x,str) for x in enabled) or len(set(enabled))!=len(enabled): raise ValueError('invalid_enabled_tools')
            all_enabled.update(enabled); menus.append(len(enabled))
            batches,assistants=parse_trajectory(json.loads(r['TRAJECTORY']),enabled)
            tasks[r['TASK']]=dict(task_id=r['TASK'],user_query=r['PROMPT'],enabled_tools=enabled,batches=batches,assistant_messages=assistants)
            calls.append(sum(len(b['calls']) for b in batches))
            missing=sorted(set(enabled)-schemas.keys())
            for i,b in enumerate(batches):
                targets=sorted({c['name'] for c in b['calls']})
                s=dict(task_id=r['TASK'],step_id=i,user_query=r['PROMPT'],enabled_tools=enabled,reference_next_tool=targets[0] if len(targets)==1 else None,reference_next_tool_set=targets,history_length=i,history_call_count=sum(len(h['calls']) for h in batches[:i]),parallel=len(b['calls'])>1,split=split(r['TASK']),schema_complete=not missing,missing_schemas=missing,**classify(targets,batches[:i],servers))
                samples.append(s)
        except (ValueError,KeyError,TypeError) as e: excluded.append(dict(task_id=r['TASK'],reason=str(e)))
    PROCESSED.mkdir(parents=True,exist_ok=True)
    dump(PROCESSED/'atlas_tasks.json',tasks); dump(PROCESSED/'atlas_samples.json',samples); dump(PROCESSED/'atlas_exclusions.json',excluded)
    dump(PROCESSED/'atlas_schemas.json',schemas); dump(PROCESSED/'server_map.json',servers)
    lengths=[len(json.dumps(tasks[s['task_id']]['batches'][:s['step_id']],ensure_ascii=False)) for s in samples]
    profile=dict(tasks_total=len(frame),tasks_parsed=len(tasks),tool_calls=sum(calls),batch_samples=len(samples),calls_per_task=distribution(calls),enabled_tools_per_task=distribution(menus),unique_enabled_tools=len(all_enabled),unique_called_tools=len({c['name'] for t in tasks.values() for b in t['batches'] for c in b['calls']}),unique_enabled_servers=len({servers.get(x,x.split('_')[0]) for x in all_enabled}),schema_catalog_count=len(schemas),schema_name_match_rate=len(all_enabled&schemas.keys())/len(all_enabled),missing_schema_tools=sorted(all_enabled-schemas.keys()),fully_matched_samples=sum(s['schema_complete'] for s in samples),groups=dict(collections.Counter(s['group'] for s in samples)),switch_subgroups=dict(collections.Counter(s['switch_subgroup'] for s in samples)),server_switch=sum(s['server_switch'] for s in samples),seen_target_ratio=sum(s['reference_tool_seen_before'] for s in samples)/len(samples),parallel_batches=sum(s['parallel'] for s in samples),parallel_batch_ratio=sum(s['parallel'] for s in samples)/len(samples),history_serialized_chars=distribution(lengths),exclusions=excluded,original_fields={c:str(frame[c].dtype) for c in frame.columns},schema_source_revision='gist 259f677da2a46a3c8abbb50bed6fc28c96340ec4; list-tools blob 4444343be47c0874fd19631b20caf2738b0168a4')
    profile.update(raw_tool_calls=sum(len(m.get('tool_calls') or []) for r in frame.to_dict('records') for m in json.loads(r['TRAJECTORY'])),fully_matched_tasks=sum(set(t['enabled_tools'])<=schemas.keys() for t in tasks.values()),schema_match_caveat='Exact NAME match only, not a guarantee of identical historical tool functionality/schema.',enabled_name_match_rate_by_occurrence=sum(x in schemas for t in tasks.values() for x in t['enabled_tools'])/sum(len(t['enabled_tools']) for t in tasks.values()),task_menu_object_format_count=sum(any(isinstance(x,dict) for x in json.loads(r['ENABLED_TOOLS'])) for r in frame.to_dict('records')))
    drift=[]
    for tid,t in tasks.items():
        for bi,b in enumerate(t['batches']):
            for c in b['calls']:
                if c['name'] not in schemas: continue
                schema=schemas[c['name']].get('inputSchema') or {}; properties=schema.get('properties',{}); required=schema.get('required',[])
                unknown=sorted(set(c['arguments'])-set(properties)); missing=sorted(set(required)-set(c['arguments']))
                if unknown or missing: drift.append(dict(task_id=tid,step_id=bi,tool=c['name'],argument_keys_absent_from_schema=unknown,required_keys_missing=missing))
    dump(PROCESSED/'schema_argument_drift.json',drift)
    profile['schema_argument_key_drift_calls']=len(drift)
    profile['schema_drift_note']='Top-level keys only; this diagnostic does not prove invalid calls or resolve historical version differences. No post-result task filtering based on drift.'
    dump(out_dir/'dataset_profile.json',{'atlas':profile})
    (out_dir/'dataset_profile.md').write_text('# MCP-Atlas 实际数据画像\n\n```json\n'+json.dumps(profile,ensure_ascii=False,indent=2)+'\n```\n',encoding='utf-8')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Serif','font.size':10,'pdf.fonttype':42})
    fig,axs=plt.subplots(1,3,figsize=(12,3.3))
    axs[0].hist(calls,bins=range(0,max(calls)+2),edgecolor='white'); axs[0].set(xlabel='Tool calls per task',ylabel='Tasks')
    axs[1].hist(menus,bins=20,edgecolor='white'); axs[1].set(xlabel='Enabled tools per task',ylabel='Tasks')
    counts=collections.Counter(s['group'] for s in samples); axs[2].bar(counts.keys(),counts.values()); axs[2].set(ylabel='Batch samples')
    fig.tight_layout(); (ROOT/'plots').mkdir(exist_ok=True)
    for ext in ['png','pdf']: fig.savefig(ROOT/f'plots/dataset_profile.{ext}',dpi=220)
    plt.close(fig)
    return profile

def toolret(out_dir=None):
    out_dir=out_dir or ROOT/'results/exp0'
    qframes=[]; tframes=[]
    for p in sorted(RAW.glob('toolret_queries__*.parquet')):
        f=pd.read_parquet(p); f['source_config']=p.name.split('__')[1]; qframes.append(f)
    for p in sorted(RAW.glob('toolret_tools__*.parquet')):
        f=pd.read_parquet(p); f['source_config']=p.name.split('__')[1]; tframes.append(f)
    queries=pd.concat(qframes,ignore_index=True); tools=pd.concat(tframes,ignore_index=True)
    queries.to_parquet(PROCESSED/'toolret_queries.parquet',index=False); tools.to_parquet(PROCESSED/'toolret_tools.parquet',index=False)
    ids=set(tools.id); labels=[json.loads(x) if isinstance(x,str) else x for x in queries.labels]
    missing=sorted({l['id'] for ls in labels for l in ls if l['id'] not in ids})
    profile=dict(queries=len(queries),tools=len(tools),unique_tool_ids=tools.id.nunique(),duplicate_tool_ids=int(tools.id.duplicated().sum()),query_columns=list(queries.columns),tool_columns=list(tools.columns),query_configs=queries.source_config.value_counts().to_dict(),tool_configs=tools.source_config.value_counts().to_dict(),label_counts=distribution([len(ls) for ls in labels]),label_relevances=dict(collections.Counter(str(l.get('relevance')) for ls in labels for l in ls)),missing_label_ids=missing,query_example=queries.iloc[0].to_dict(),tool_example=tools.iloc[0].to_dict())
    dump(PROCESSED/'toolret_profile.json',profile)
    p=out_dir/'dataset_profile.json'; joint=load(p); joint['toolret']=profile; dump(p,joint)
    return profile
