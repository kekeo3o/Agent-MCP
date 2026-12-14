"""Independent recorded-world routing on pinned DynamicMCPBench public traces."""
import collections
from datetime import datetime
import json
import logging
import numpy as np
import pandas as pd
from .common import ROOT,load,dump,start,estimate,holm,finish
from .exp13 import pair_metrics
from ..phase2.core import append_rows
from ..phase2.history import Tokens,components,field_value,render,FACTORS
from ..phase2.engine import CachedDense
from ..retrieval import Library,tool_text,tokenize,INSTRUCTION,order,rrf

CFG=ROOT/'configs/phase3_external_dynamic.json'
RAW=ROOT/'data/raw/phase3/external_candidates/TokenWasteGroup__DynamicMCPBench'
def stamp(text):return datetime.fromisoformat(text.replace('Z','+00:00'))
def batch_trace(trace):
    menu={};mapping={}
    for server,tools in trace['tool_specs'].items():
        for tool in tools:
            name=server+'::'+tool['name'];assert name not in menu
            menu[name]=dict(name=name,description=tool.get('description'),inputSchema=tool['input_schema']);mapping[name]=server
    batches=[]
    for step in sorted(trace['steps'],key=lambda x:(stamp(x['started_at']),x['step_id'])):
        begin=stamp(step['started_at']);end=stamp(step['ended_at']);assert end>=begin
        call=dict(name=step['server_id']+'::'+step['tool_name'],arguments=step['arguments'],observation=step['result'],
            successful=step['status']=='success' and not (step['result'] or {}).get('isError',False),source_step_id=step['step_id'])
        assert call['name'] in menu
        if batches and begin<batches[-1]['end']:
            batches[-1]['calls'].append(call);batches[-1]['end']=max(batches[-1]['end'],end)
        else:batches.append(dict(begin=begin,end=end,calls=[call]))
    return menu,mapping,batches

def prepare():
    specs={x['source_trace_id']:x for x in map(json.loads,(RAW/'specs.jsonl').read_text(encoding='utf8').splitlines())}
    assert len(specs)==1845
    tasks=[];exclusions=[];profile=collections.Counter()
    for line in (RAW/'traces.jsonl').open(encoding='utf8'):
        trace=json.loads(line)
        if trace['trace_id'] not in specs:continue
        spec=specs[trace['trace_id']]
        try:menu,mapping,batches=batch_trace(trace)
        except Exception as exc:
            exclusions.append(dict(task_id=spec['task_id'],reason='unreliable_trace',error=repr(exc)));continue
        task=dict(task_id=spec['task_id'],source_trace_id=trace['trace_id'],user_query=spec['prompt'],schemas=menu,mapping=mapping,
                  batches=[dict(calls=b['calls']) for b in batches])
        profile['tasks']+=1;profile['calls']+=sum(len(b['calls']) for b in batches);profile['parallel_batches']+=sum(len(b['calls'])>1 for b in batches)
        tasks.append(task)
    destination=ROOT/'data/processed/phase3/dynamic';destination.mkdir(parents=True,exist_ok=True)
    dump(destination/'tasks.json',tasks);dump(destination/'parser_exclusions.json',exclusions)
    dump(destination/'profile.json',dict(counts=dict(profile),raw_specs=len(specs),eligible_trace_tasks=len(tasks),parser_exclusions=len(exclusions),reference='Observed successful calls, not exclusive action correctness',
        source_revision=load(ROOT/'data/metadata/phase3/external/TokenWasteGroup__DynamicMCPBench/info.json')['sha']))
    return tasks,exclusions

def fast_components(history,budgets,tok,serialized,lengths):
    records=[]
    for i,batch in enumerate(history):
        for j,call in enumerate(batch['calls']):
            key=id(call)
            if key not in serialized:serialized[key]=dict(I=call['name'],A=json.dumps(call['arguments'],ensure_ascii=False,separators=(',',':')),O=json.dumps(call['observation'],ensure_ascii=False,separators=(',',':')))
            records.append(dict(round=i,call=j,**serialized[key]))
    values={};audit=[]
    for field in 'IAO':
        value,kept=field_value(records,field,budgets[field],tok)
        for record in records:
            text=record[field]
            if text not in lengths:lengths[text]=tok.n(text)
        raw=sum(lengths[record[field]] for record in records)
        # BERT WordPiece whitespace boundaries are independent. Check short real prefixes.
        original='\n'.join(record[field] for record in records)
        if len(original)<10000:assert raw==tok.n(original)
        complete=all(record['round'] in kept and (record[field] in value or json.dumps(record[field],ensure_ascii=False)[1:-1] in value) for record in records)
        values[field]=value
        audit.append(dict(field=field,raw_tokens=raw,raw_count_method='sum of separately tokenized records at newline boundaries; short-prefix exact agreement asserted',retained_tokens=tok.n(value),budget=budgets[field],retained_rounds=kept,source_rounds=len(history),truncated=not complete))
    return values,audit

def reuse_complete_tasks(out,source):
    raw_keys=collections.defaultdict(set);pair_keys=collections.defaultdict(set)
    for line in (source/'raw_rankings.jsonl').open(encoding='utf8'):
        row=json.loads(line);raw_keys[row['task_id']].add((row['step_id'],row['router'],row['condition']))
    old_rows=[json.loads(line) for line in (source/'paired_rows.jsonl').open(encoding='utf8')]
    for row in old_rows:pair_keys[row['task_id']].add((row['step_id'],row['router'],row['pair'],row['k']))
    done=set()
    for task,keys in raw_keys.items():
        steps={x[0] for x in keys};expected={(step,router,condition) for step in steps for router in ['bm25','bge','hybrid'] for condition in FACTORS}
        pair_expected={(step,router,low+'->'+high,str(k)) for step in steps for router in ['bm25','bge','hybrid'] for low,high in load(CFG)['identity_pairs'] for k in load(CFG)['ks']}
        if keys==expected and pair_keys[task]==pair_expected:done.add(task)
    reused=[row for row in old_rows if row['task_id'] in done]
    append_rows(out/'paired_rows.jsonl',reused)
    with (out/'raw_rankings.jsonl').open('w',encoding='utf8') as target:
        for line in (source/'raw_rankings.jsonl').open(encoding='utf8'):
            if json.loads(line)['task_id'] in done:target.write(line)
    dump(out/'reused_completed_tasks.json',dict(source_run=str(source.relative_to(ROOT)),tasks=sorted(done),rows=len(reused),policy='Only tasks with all eight conditions,3retrievers and all4pairs x8budgets for every retained step. No new independent model inference.'))
    return done,reused

def resource_size(history,cfg):
    lengths=[len(json.dumps(call[field],ensure_ascii=False,separators=(',',':'))) for batch in history for call in batch['calls'] for field in ['arguments','observation']]
    return sum(lengths),max(lengths,default=0)

def run(name='main_v3_resource_bound',config=None,reuse=False):
    cfg=load(config or CFG);out=start('exp16_dynamic',name,cfg);tasks,exclusions=prepare();tok=Tokens();dense=CachedDense(cfg)
    raw_rows=[];summaries=[];input_audit=[]
    old=ROOT/'results/phase3/exp16_dynamic/main_v1'
    done,raw_rows=reuse_complete_tasks(out,old) if reuse and old.exists() and name!='main_v1' else (set(),[])
    for ti,task in enumerate(tasks):
        if task['task_id'] in done:continue
        logging.info('Preparing external task %s/%s %s',ti+1,len(tasks),task['task_id'])
        menu=task['schemas'];mapping=task['mapping'];ids=sorted(menu)
        plans=[];samples=[];serialized={};lengths={}
        for index,batch in enumerate(task['batches']):
            if index==0:continue
            if not all(c['successful'] for c in batch['calls']):
                exclusions.append(dict(task_id=task['task_id'],step_id=index,reason='failed_reference_target_batch'));continue
            history=task['batches'][:index];old={c['name'] for c in history[-1]['calls']};seen={c['name'] for b in history for c in b['calls']};refs={c['name'] for c in batch['calls']}
            history_chars,maximum_field=resource_size(history,cfg)
            if history_chars>cfg.get('max_history_chars',float('inf')) or maximum_field>cfg.get('max_single_past_field_chars',float('inf')):
                exclusions.append(dict(task_id=task['task_id'],step_id=index,reason='history_processing_resource_limit',history_chars=history_chars,max_past_field_chars=maximum_field));continue
            oldservers={mapping[t] for t in old};targets={mapping[t] for t in refs}
            group='repeat_tool' if refs & old else 'switch_same_server' if targets & oldservers else 'switch_across_servers'
            values,audit=fast_components(history,cfg['budgets'],tok,serialized,lengths)
            inputs={condition:render(task['user_query'],values,condition) for condition in FACTORS}
            if max(tok.n(INSTRUCTION+text,special=True) for text in inputs.values())>512:
                exclusions.append(dict(task_id=task['task_id'],step_id=index,reason='fixed_budget_context_overflow'));continue
            input_audit.extend(dict(task_id=task['task_id'],step_id=index,**a) for a in audit)
            sample=dict(task_id=task['task_id'],step_id=index,subgroup=group,old=old,seen=seen,refs=refs,oldservers=oldservers,targetservers=targets,inputs=inputs)
            samples.append(sample);plans.extend(inputs.values())
        if not samples:continue
        library=Library(ids,[tool_text(menu[name]) for name in ids],dense,cfg)
        vectors=dict(zip(plans,dense.query(plans)));task_rows=[];rankings=[]
        docs_truncated=sum(tok.n(tool_text(menu[name]),special=True)>512 for name in ids)
        for sample in samples:
            ranks={router:{} for router in ['bm25','bge','hybrid']}
            for condition,text in sample['inputs'].items():
                bge_bm,emb=library.score(text,vectors[text]);scores=dict(bm25=bge_bm,bge=emb,hybrid=rrf([bge_bm,emb],cfg['rrf_k']))
                for router,score in scores.items():
                    ranks[router][condition]=[ids[i] for i in order(score)]
                    rankings.append(dict(task_id=task['task_id'],step_id=sample['step_id'],router=router,condition=condition,
                        ranking=ranks[router][condition],scores=np.asarray(score).tolist(),actual_input=text,input_tokens=tok.n(INSTRUCTION+text,special=True),
                        reference_tools=sorted(sample['refs']),previous_tools=sorted(sample['old']),seen_tools=sorted(sample['seen']),mapping=mapping))
            for router,conditions in ranks.items():
                for low,high in cfg['identity_pairs']:
                    before=conditions[low];after=conditions[high]
                    rb={t:i+1 for i,t in enumerate(before)};rh={t:i+1 for i,t in enumerate(after)}
                    unused_old=[t for t in ids if t not in sample['seen'] and mapping[t] in sample['oldservers']]
                    unused_other=[t for t in ids if t not in sample['seen'] and mapping[t] not in sample['oldservers']]
                    old_prom=np.mean([rb[t]-rh[t] for t in unused_old]) if unused_old else np.nan
                    other_prom=np.mean([rb[t]-rh[t] for t in unused_other]) if unused_other else np.nan
                    for kval in cfg['ks']:
                        k=len(ids) if kval=='All' else min(kval,len(ids))
                        task_rows.append(dict(task_id=task['task_id'],step_id=sample['step_id'],router=router,pair=low+'->'+high,k=str(kval),effective_k=k,
                            subgroup=sample['subgroup'],menu_size=len(ids),document_truncated_count=docs_truncated,old_unused_count=len(unused_old),other_unused_count=len(unused_other),
                            old_promotion=old_prom,other_promotion=other_prom,spillover_difference=old_prom-other_prom,
                            **pair_metrics(before,after,k,sample,mapping)))
        append_rows(out/'raw_rankings.jsonl',rankings);append_rows(out/'paired_rows.jsonl',task_rows);raw_rows.extend(task_rows)
        tok.ids.cache_clear()
        if ti%50==0:logging.info('External task %s/%s; evaluated steps %s',ti+1,len(tasks),len(samples));dense.save()
    dense.save();dump(out/'excluded_samples.json',exclusions);pd.DataFrame(input_audit).to_parquet(out/'input_length_audit.parquet',index=False)
    frame=pd.DataFrame(raw_rows).groupby(['task_id','step_id','router','k','subgroup']).mean(numeric_only=True).reset_index()
    metrics=[c for c in frame if c.startswith(('base_','history_','delta_')) or c in ['gain','harm','server_exclusion','unused_old_new_count','crowd_server','crowd_reference','old_promotion','other_promotion','spillover_difference']]
    ci=[]
    for (router,k,group),g in frame.groupby(['router','k','subgroup']):
        for metric in metrics:ci.append(dict(router=router,k=k,subgroup=group,metric=metric,**estimate(g,g[metric],cfg)))
    ci=pd.DataFrame(ci);summary=frame.groupby(['router','k','subgroup'])[metrics].mean().reset_index()
    primary=ci[(ci.k=='5')&(ci.subgroup=='switch_across_servers')&ci.metric.isin(['delta_hit','delta_server_hit','unused_old_new_count','server_exclusion'])].copy()
    within=[]
    for router,g in frame[(frame.k=='5')&frame.subgroup.isin(['switch_same_server','switch_across_servers'])].groupby('router'):
        wide=g.groupby(['task_id','subgroup']).delta_hit.mean().unstack().dropna();v=wide.switch_across_servers-wide.switch_same_server
        within.append(dict(router=router,k='5',subgroup='within_task',metric='cross_minus_same_hit5',**estimate(pd.DataFrame({'task_id':v.index}),v.to_numpy(),cfg)))
    primary=pd.concat([primary,pd.DataFrame(within)],ignore_index=True);primary['family']='external_dynamic_15';holm(primary).to_csv(out/'primary_holm.csv',index=False)
    finish(out,frame,summary,ci,dict(status='completed',tasks=frame.task_id.nunique(),steps=len(frame[['task_id','step_id']].drop_duplicates()),
        groups=frame[(frame.router=='bge')&(frame.k=='5')].subgroup.value_counts().to_dict(),exclusions=len(exclusions),external_source='DynamicMCPBench fixed revision',
        causal_limit='Model-generated released reference paths; exploratory goal task rewritten after trace generation, not live execution replication; alternatives may be useful',
        parallel='Only completed prior interval batches; overlapping target calls are one reference set',primary_family_size=15))
    return out
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--name',default='main_v3_resource_bound');parser.add_argument('--config',default=str(ROOT/'configs/phase3_external_dynamic_resource_bound.json'));parser.add_argument('--reuse-existing',action='store_true');args=parser.parse_args();print(run(args.name,args.config,args.reuse_existing))
