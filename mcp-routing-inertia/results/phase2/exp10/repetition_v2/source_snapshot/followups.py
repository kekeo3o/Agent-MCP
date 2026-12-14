"""Explicit small transfer controls; separate protocol from the frozen formal run."""
import argparse,json,time,logging
import pandas as pd
from ..common import ROOT,load,dump
from .core import P2,digest,start_run,dataset,key,append_rows,bootstrap
from .history import Tokens,components,render
from ..retrieval import tokenize
from .provenance import guard

def low_overlap_candidate(ids,schemas,query_words,previous):
    candidates=[name for name in ids if name not in previous]
    return min(candidates,key=lambda name:len(query_words&set(tokenize(schemas[name].get('description') or ''))))
from . import llm

def run(cfg,name,mode,resume=False):
    if not (P2/'exp10/formal_v1/factorial_effects.csv').exists(): raise RuntimeError('Wait for formal run and analysis before transfer controls')
    original=llm.prompt_payload
    def controlled_payload(query,history,menu,cfg):
        p=original(query,history,menu,cfg)
        p['messages'][0]['content']+=' Diagnostic identity fields are controlled text labels: they do not establish that a named tool was ever executed, and repetition never implies additional calls.'
        return p
    llm.prompt_payload=controlled_payload
    # Header clarification is fixed for every control, not changed based on outputs.
    out=P2/'exp10'/name; guard(out,[__file__],resume)
    dump(out/'followup_protocol.json',dict(source_sha256=digest(__file__),mode=mode,note='All variants share the same diagnostic-label clarification. Source labels are not factual assertions of execution. Do not pool absolute performance with formal prompt protocol.'))
    try: controls(cfg,name,mode,resume)
    finally: llm.prompt_payload=original

def controls(cfg,name,mode,resume=False):
    out=start_run('exp10',name,cfg,resume); llm.server(cfg); tok=Tokens(llm.MODEL_DIR/'qwen_tokenizer.json'); tasks,schemas,_=dataset(dict(cfg,task_limit=None)); settings=cfg.get('controls',{})
    panel=load(P2/'exp10'/settings.get('formal_run','formal_v1')/'selected_samples.json')
    if mode=='repetition': samples=sorted([s for s in panel if s['group']=='switch'],key=lambda s:key(s['task_id'],'llm-repeat'))[:settings.get('repetition_samples',8)]
    else: samples=sum([sorted([s for s in panel if s['group']==group],key=lambda s:key(s['task_id'],'llm-ids'))[:settings.get('identity_per_group',3)] for group in ['repeat','switch']],[])
    dump(out/'selected_samples.json',samples); completed=set()
    if (out/'rows.jsonl').exists():
        old=pd.read_json(out/'rows.jsonl',lines=True); completed=set(zip(old.task_id,old.step_id,old.condition))
    sampler=llm.ResourceSampler(); sampler.start(); began=time.perf_counter(); count=0
    for s in samples:
        t=tasks[s['task_id']]; values,a=components(t['batches'][:s['step_id']],cfg['llm']['budgets'],tok); ids=sorted(t['enabled_tools']); qwords=set(tokenize(t['user_query'])); unrelated=low_overlap_candidate(ids,schemas,qwords,s['unique_previous_tools']); variants=[]
        if mode=='repetition':
            mapping=llm.compact_ids(ids,23,s['task_id']); menu,ma=llm.menu_for(t,schemas,mapping,0,tok,cfg); previous=s['previous_tools'][0]; namewords=set(w for n in ids for w in tokenize(n)); word=next((x for x in sorted(qwords,key=lambda w:(-len(w),w)) if x not in namewords),'request')
            for n in settings.get('repetitions',[0,1,3,10]):
                target=tok.n(' '.join([previous]*n))
                for kind,identity in [('old',' '.join([previous]*n)),('neutral',tok.filler(target)),('unrelated',' '.join([unrelated]*n)),('query_word',' '.join([word]*n))]:
                    if kind not in ['old','neutral'] and tok.n(identity)<target: identity+=' '+tok.filler(max(0,target-tok.n(identity)-1))
                    v=dict(values,I='Diagnostic repetition of ONE identity label (no additional calls):\n'+tok.clip(identity,max(0,cfg['llm']['budgets']['I']-16))); variants.append((f'C_{kind}_{n}','C_old_0',mapping,menu,render('',v,'F111').strip(),dict(control=kind,repetition=n,actual_identity_tokens=tok.n(identity),target_identity_tokens=target,identity_truncated=tok.n(identity)>max(0,cfg['llm']['budgets']['I']-16),state_hash=key(values['A'],values['O']),intervention_identity=previous if kind=='old' else unrelated if kind=='unrelated' else None,menu_audit=ma)))
        else:
            names=[c['name'] for b in t['batches'][:s['step_id']] for c in b['calls']]
            for seed in cfg['mapping_seeds']:
                mapping=llm.compact_ids(ids,seed,s['task_id'])
                for variant in ['hidden','augmented']:
                    menu,ma=llm.menu_for(t,schemas,mapping,0,tok,cfg)
                    for entry in menu:
                        if variant=='hidden': entry['name']=entry['id']
                    for kind,identity in [('none',''),('previous','\n'.join(mapping[x] for x in names)),('unrelated','\n'.join([mapping[unrelated]]*len(names)))]:
                        cond=f'ID_{variant}_{seed}_{kind}'; baseline=f'ID_{variant}_{seed}_none'; v=dict(values,I=tok.clip(identity,cfg['llm']['budgets']['I'])); variants.append((cond,baseline,mapping,menu,render('',v,'F111').strip(),dict(variant=variant,mapping_seed=seed,control=kind,menu_audit=ma,residual_full_name_mentions=sum(json.dumps(menu).count(x)+v['A'].count(x)+v['O'].count(x) for x in ids))))
        for condition,baseline,mapping,menu,history,extra in variants:
            if (s['task_id'],s['step_id'],condition) in completed: continue
            result=llm.infer(llm.prompt_payload(t['user_query'],history,menu,cfg),cfg,tok); row=llm.evaluate_row(s,condition,0,mapping,result); row.update(baseline_condition=baseline,**{k:v for k,v in extra.items() if k!='menu_audit'}); append_rows(out/'llm_router_outputs.jsonl',[dict(task_id=s['task_id'],step_id=s['step_id'],condition=condition,candidate_mapping=mapping,**extra,**result)]); append_rows(out/'rows.jsonl',[row]); count+=1
            if count%10==0: logging.info('Control %s calls %s elapsed %.1fs',mode,count,time.perf_counter()-began)
    f=pd.read_json(out/'rows.jsonl',lines=True); f.to_parquet(out/'per_sample_results.parquet',index=False); f.to_parquet(out/'llm_router_per_sample.parquet',index=False); f[~f.valid.astype(bool)].to_csv(out/'llm_router_invalid_outputs.csv',index=False); f.groupby(['condition','group'])[['hit@1','hit@3','hit@5','mrr_at5','valid','previous_exposure@5']].agg(['mean','count']).to_csv(out/'summary.csv'); cis=[]
    for condition,g in f.groupby('condition'):
        base=f[f.condition==g.baseline_condition.iloc[0]]
        for metric in ['hit@1','hit@5','mrr_at5','previous_exposure@5']:
            p=g[['task_id','step_id',metric]].merge(base[['task_id','step_id',metric]],on=['task_id','step_id'],suffixes=('','_base')); cis.append(dict(condition=condition,metric=metric,**bootstrap(p[metric]-p[metric+'_base'],p.task_id,cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(cis).to_csv(out/'bootstrap_ci.csv',index=False); llm.rank_diagnostics(f,out); dump(out/'metrics.json',dict(status='completed',mode=mode,samples=len(samples),attempts=len(f),valid_outputs=int(f.valid.sum()),elapsed_seconds=time.perf_counter()-began,resources=sampler.finish(),scope='Fixed hash-selected transfer controls; no real execution'))

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--config',default='configs/phase2_llm_formal.json'); p.add_argument('--name',required=True); p.add_argument('--mode',choices=['repetition','identity'],required=True); p.add_argument('--resume',action='store_true'); a=p.parse_args(); run(load(ROOT/a.config),a.name,a.mode,a.resume)
