import json
import hashlib
import logging
import shutil
import time
import numpy as np
import pandas as pd
from ..common import ROOT,dump,load
from ..retrieval import Dense,Library,INSTRUCTION,order,rrf,tool_text,tokenize
from ..metrics import retrieval_metrics,inertia_metrics
from .core import dataset,start_run,checkpoint_keys,append_rows,finish_rows,key
from .history import Tokens,components,render,FACTORS,raw_records,normalize,residuals

class CachedDense(Dense):
    def __init__(self,cfg):
        self.revision=load(ROOT/'data/raw/bge_info.json')['sha']; super().__init__(cfg)
    def key(self,text):
        return hashlib.sha256((self.revision+'|CLS|L2|'+str(self.max_length)+'|'+text).encode()).hexdigest()

def map_ids(ids,seed,task_id):
    rng=np.random.default_rng(int(key(task_id,seed,'opaque-id')[:8],16)); numbers=rng.choice(np.arange(10000,100000),len(ids),replace=False)
    return dict(zip(ids,[f'Tool_{n}' for n in numbers]))

def low_relevance(lib,query,previous):
    score=lib.bm25.get_scores(tokenize(query))
    return next(lib.ids[i] for i in np.argsort(score,kind='stable') if lib.ids[i] not in previous)

def plans(exp,s,t,schemas,lib,tok,cfg,mapping=None,menu_variant='native'):
    history=t['batches'][:s['step_id']]; q=t['user_query']; result=[]
    if exp=='exp7':
        for rep in cfg['representations']:
            if rep=='R2':
                rounds=[components([b],cfg['budgets'],tok,offset=i)[0] for i,b in enumerate(history)]
                for cond in FACTORS:
                    parts=[q] if cond=='F000' else [q]+[render(q,v,cond) for v in rounds]
                    result.append(dict(condition=cond,representation=rep,parts=parts,weights=[1] if len(parts)==1 else [1]+[1/len(rounds)]*len(rounds)))
            else:
                values,a=components(history,cfg['budgets'],tok,rep=='R3')
                for cond in FACTORS:
                    text=render(q,values,cond,tok,rep=='R1_length_matched')
                    result.append(dict(condition=cond,representation=rep,parts=[text],weights=[1],field_hashes={f:key(values[f]) for bit,f in zip(cond[1:],'IAO') if bit=='1'},field_audit=a))
    elif exp=='exp8':
        values,a=components(history,cfg['repetition_budgets'],tok); previous=s['previous_tools'][0]
        unrelated=low_relevance(lib,q,s['unique_previous_tools']); identities=set(x for name in lib.ids for x in tokenize(name))
        query_words=[w for w in tokenize(q) if w not in identities]
        word=max(query_words,key=len) if query_words else 'request'
        for n in cfg['repetitions']:
            repeated=' '.join([previous]*n); target_tokens=tok.n(repeated)
            for kind,text in [('old_identity',repeated),('neutral',tok.filler(target_tokens)),('low_relevance_tool',' '.join([unrelated]*n)),('query_word',' '.join([word]*n))]:
                # Match non-old controls to target token length; record actual deviation.
                if kind not in ['old_identity','neutral'] and tok.n(text)<target_tokens:
                    text=text+' '+tok.filler(max(0,target_tokens-tok.n(text)-1))
                raw_n=tok.n(text); v=dict(values,I=tok.clip(text,cfg['repetition_budgets']['I']))
                text=render(q,v,'F111')
                result.append(dict(condition=kind,representation='fixed_state',repetition=n,parts=[text],weights=[1],identity_truncated=raw_n>cfg['repetition_budgets']['I'],identity_tokens=tok.n(v['I']),target_identity_tokens=target_tokens,control_token_deviation=tok.n(v['I'])-target_tokens,intervention_identity=unrelated if kind=='low_relevance_tool' else previous if kind=='old_identity' else word if kind=='query_word' else None,state_hash=key(values['A'],values['O'])))
        v=dict(values,I=tok.clip(json.dumps({'same_completed_record':previous},separators=(',',':')),cfg['repetition_budgets']['I']))
        result.append(dict(condition='structured_same_record',representation='fixed_state',repetition=1,parts=[render(q,v,'F111')],weights=[1],identity_truncated=False,state_hash=key(values['A'],values['O'])))
    else:
        values,a=components(history,cfg['budgets'],tok)
        if mapping is None:
            names=[c['name'] for b in history for c in b['calls']]
            views={'L0':'','L1':'\n'.join(names),'L2':'\n'.join(normalize(n) for n in names),'L3':'\n'.join(schemas[n].get('description') or '' for n in names),'L5':'\n'.join(n+' '+(schemas[n].get('description') or '') for n in names)}
        else:
            previous=s['previous_tools'][0]; unrelated=low_relevance(lib,q,s['unique_previous_tools'])
            names=[c['name'] for b in history for c in b['calls']]
            views={'L4_none':'','L4_previous':'\n'.join(mapping[n] for n in names),'L4_unrelated':'\n'.join([mapping[unrelated]]*len(names))}
        for cond,identity in views.items():
            v=dict(values,I=tok.clip(identity,cfg['budgets']['I']))
            result.append(dict(condition=cond,representation=menu_variant,parts=[render(q,v,'F111')],weights=[1],identity_tokens=tok.n(v['I']),identity_truncated=tok.n(identity)>cfg['budgets']['I'],identity_view_note='L3 uses real descriptions, not equal-information paraphrases',state_hash=key(values['A'],values['O'])))
    return result

def score_plan(plan,lib,vectors,cfg):
    arrays=[lib.score(text,vectors[text]) for text in plan['parts']]
    b=arrays[0][0] if len(arrays)==1 else rrf([a[0] for a in arrays],cfg['rrf_k'],plan['weights'])
    d=arrays[0][1] if len(arrays)==1 else rrf([a[1] for a in arrays],cfg['rrf_k'],plan['weights'])
    return {'bm25':b,'bge':d,'hybrid':rrf([b,d],cfg['rrf_k'])}

def run(exp,cfg,name,resume=False):
    out=start_run(exp,name,cfg,resume); started=time.perf_counter(); tasks,schemas,samples=dataset(cfg); tok=Tokens()
    target_cache=ROOT/'.cache/embeddings/bge-small-fp32_phase2.npz'; old_cache=ROOT/'.cache/embeddings/bge-small-fp32.npz'
    if not target_cache.exists() and old_cache.exists(): shutil.copyfile(old_cache,target_cache)
    dense=CachedDense(cfg); done=checkpoint_keys(out); ids_by_task={tid:[s for s in samples if s['task_id']==tid and (exp!='exp8' or s['group']=='switch')] for tid in tasks}
    mapped_tasks=set(sorted(tasks,key=lambda tid:key(tid,'exp9-mapped'))[:cfg.get('mapped_task_limit',64)])
    for ti,(tid,t) in enumerate(tasks.items()):
        if tid in done: continue
        ids=sorted(t['enabled_tools']); task_rows=[]; audit=[]
        variants=[('native',-1,None)]
        if exp=='exp9' and tid in mapped_tasks: variants +=[(mode,seed,map_ids(ids,seed,tid)) for seed in cfg['mapping_seeds'] for mode in ['hidden_name_id','native_name_plus_id']]
        for variant,seed,mapping in variants:
            if mapping:
                texts=[(mapping[x]+'\n'+(x+'\n' if variant=='native_name_plus_id' else '')+(schemas[x].get('description') or '')+'\n'+json.dumps(schemas[x].get('inputSchema',{}),ensure_ascii=False)) for x in ids]
            else: texts=[tool_text(schemas[x]) for x in ids]
            lib=Library(ids,texts,dense,cfg)
            append_rows(out/'menus.jsonl',[dict(task_id=tid,menu_variant=variant,mapping_seed=seed,native_tools=ids,display_ids=mapping,actual_document_texts=texts,residual_native_names=sum(residuals(text,ids)['exact_tool_name_mentions'] for text in texts) if mapping else None)])
            per=[]
            for s in ids_by_task[tid]:
                for p in plans(exp,s,t,schemas,lib,tok,cfg,mapping,variant): per.append((s,p))
            all_text=list(dict.fromkeys(text for s,p in per for text in p['parts']))
            if not all_text: continue
            vectors=dict(zip(all_text,dense.query(all_text)))
            baselines={}
            for s,p in per:
                base_condition='F000' if exp=='exp7' else 'old_identity' if exp=='exp8' else 'L0' if mapping is None else 'L4_none'
                if p['condition']==base_condition and (exp!='exp8' or p.get('repetition')==0):
                    baselines[(s['step_id'],p['representation'])]=score_plan(p,lib,vectors,cfg)
            for s,p in per:
                lengths=[tok.n(INSTRUCTION+text,True) for text in p['parts']]
                if max(lengths)>512: raise ValueError(f'Predeclared field budgets exceed model context: {tid}/{s["step_id"]}/{p["condition"]}')
                scores=score_plan(p,lib,vectors,cfg); base=baselines[(s['step_id'],p['representation'])]
                input_hash=key(p['parts'],p['weights']); audit.append(dict(task_id=tid,step_id=s['step_id'],condition=p['condition'],representation=p['representation'],mapping_seed=seed,input_hash=input_hash,input_tokens=lengths,actual_inputs=p['parts'],**{k:v for k,v in p.items() if k not in ['parts','weights','condition','representation']}))
                for router,score in scores.items():
                    ranked=[ids[i] for i in order(score)]; br=[ids[i] for i in order(base[router])]
                    row={k:v for k,v in s.items() if k not in ['user_query','enabled_tools','missing_schemas']}
                    row.update(condition=p['condition'],representation=p['representation'],mapping_seed=seed,router=router,repetition=p.get('repetition'),ranking=ranked,scores=np.asarray(score).tolist(),input_hash=input_hash,max_input_tokens=max(lengths),total_input_tokens=sum(lengths),identity_truncated=p.get('identity_truncated',False),identity_tokens=p.get('identity_tokens'),control_token_deviation=p.get('control_token_deviation'),intervention_identity=p.get('intervention_identity'),state_hash=p.get('state_hash'),**retrieval_metrics(ranked,s['reference_next_tool_set'],[1,3,5]),**inertia_metrics(ranked,br,s['reference_next_tool_set'],s['previous_tools'],s['unique_previous_tools'],s['group'],[1,3,5]))
                    task_rows.append(row)
        append_rows(out/'rows.jsonl',task_rows); append_rows(out/'input_audit.jsonl',audit); done.add(tid); dump(out/'completed_tasks.json',sorted(done))
        if ti%20==0: dense.save(); logging.info('%s tasks %s/%s elapsed %.1fs',exp,ti+1,len(tasks),time.perf_counter()-started)
    dense.save(); frame=finish_rows(out,exp)
    keys=['router','representation','condition']+(['mapping_seed'] if exp=='exp9' else [])+(['repetition'] if exp=='exp8' else [])
    summaries=[]
    for grp,g in frame.groupby(keys,dropna=False):
        for label,sub in __import__('routing_inertia.phase2.core',fromlist=['groups']).groups(g):
            if not len(sub): continue
            summaries.append(dict(zip(keys,grp),subgroup=label,n=len(sub),n_tasks=sub.task_id.nunique(),**{m:sub[m].mean() for m in ['hit@1','hit@3','hit@5','mrr','previous_rank','reference_rank','inertia_rank','inertia_exit@5','gain@1','harm@1']}))
    pd.DataFrame(summaries).to_csv(out/'summary.csv',index=False)
    dump(out/'metrics.json',dict(status='completed',experiment=exp,rows=len(frame),samples=frame[['task_id','step_id']].drop_duplicates().shape[0],tasks=frame.task_id.nunique(),elapsed_seconds=time.perf_counter()-started,scope='internal controlled representation exploration; reference matching not execution failure',random_mapping_task_limit=cfg.get('mapped_task_limit',64) if exp=='exp9' else None))
    logging.info('Completed %s rows=%s',exp,len(frame))
    return out
