"""Predeclared identity-field interventions on true benchmark histories."""
import collections
import hashlib
import json
import logging
import re
import numpy as np
import pandas as pd
from .common import ROOT,REPORT,CFG,load,dump,start,inputs,catalog,context,estimate,finish
from .exp13 import pair_metrics
from ..phase2.history import Tokens,components,render
from ..phase2.engine import CachedDense
from ..retrieval import Library,tool_text,tokenize,rrf,order,INSTRUCTION

def hashed(*args): return hashlib.sha256(json.dumps(args,sort_keys=True).encode()).hexdigest()

def names_for(ids,mapping,seed,tid,grouping='true'):
    # Keep the exact same Server/Tool ID strings; random intervention changes
    # assignment only, not a second uncontrolled set of numeric identifiers.
    rng=np.random.default_rng(int(hashed(seed,tid,'true')[:8],16))
    servers=sorted({mapping[t] for t in ids}); sn=rng.choice(90000,len(servers),replace=False)+10000
    tn=rng.choice(900000,len(ids),replace=False)+100000
    server={s:f'S{n}' for s,n in zip(servers,sn)}; tool={t:f'T{n}' for t,n in zip(ids,tn)}
    assigned={t:server[mapping[t]] for t in ids}
    if grouping=='random':
        labels=list(assigned.values()); rng.shuffle(labels); assigned=dict(zip(ids,labels))
    return server,tool,assigned

def replace_identity_mentions(text,replacements):
    # Exact literal, longest first, one pass; never execute content or infer semantics.
    if not replacements: return text
    pattern=re.compile(r'(?<![A-Za-z0-9])(?:'+'|'.join(re.escape(x) for x in sorted(replacements,key=len,reverse=True))+r')(?![A-Za-z0-9])')
    return pattern.sub(lambda m:replacements[m.group(0)],text)

def representations(ids,schemas,mapping,seed,tid,n,mode,grouping='true'):
    servers,tools,assigned=names_for(ids,mapping,seed,tid,grouping)
    functions={t:t[len(mapping[t])+1:] if t.startswith(mapping[t]+'_') else tools[t] for t in ids}
    clashes=collections.Counter(functions.values())
    if n=='N0': display={t:t for t in ids}
    elif n=='N1': display={t:functions[t]+(' '+tools[t] if clashes[functions[t]]>1 else '') for t in ids}
    elif n=='N2': display={t:assigned[t]+' '+functions[t] for t in ids}
    elif n=='N3': display={t:mapping[t]+' '+tools[t] for t in ids}
    elif n=='N4': display=tools
    elif n=='N5': display={t:assigned[t]+' '+tools[t] for t in ids}
    elif n=='N6': display={t:'Server: '+assigned[t]+'; Tool: '+tools[t] for t in ids}
    else: raise ValueError(n)
    if mode=='consistent_replacement' and n!='N0':
        raise ValueError('Legacy broad substring replacement is not a semantics-preserving control. Use audited_reference_replacement.')
    replacements={t:display[t] for t in ids} if mode=='audited_reference_replacement' and n!='N0' else {}
    # Retain real descriptions and input schema; only declared literal identity mentions replaced.
    texts=[]; residuals=[]
    for t in ids:
        body=(schemas[t].get('description') or '')+'\n'+json.dumps(schemas[t].get('inputSchema',{}),ensure_ascii=False)
        body=replace_identity_mentions(body,replacements)
        texts.append(display[t]+'\n'+body)
        residuals.append(sum(body.lower().count(s.lower()) for s in servers))
    return display,texts,tools,assigned,replacements,sum(residuals)

def control_ids(ids,schemas,mapping,s,baseline):
    # Target labels are deliberately absent. Match to previous tool on observable features.
    old=s['previous_tools'][0]; seen=set(s['unique_previous_tools']); oldserver=mapping[old]
    rank={t:i for i,t in enumerate(baseline)}; servers=collections.Counter(mapping[t] for t in ids)
    def words(t):return set(tokenize(schemas[t].get('description') or ''))
    oldwords=words(old)
    def distance(t):
        w=words(t); sim=len(w&oldwords)/max(1,len(w|oldwords))
        return abs(rank[t]-rank[old])/max(1,len(ids)-1)+abs(servers[mapping[t]]-servers[oldserver])/len(ids)+(1-sim)
    available=[t for t in ids if t not in seen and mapping[t]!=oldserver]
    return min(available,key=lambda t:(distance(t),t)) if available else None

def metrics(rank,base,s,t,mapping):
    ctx=context(s,t,mapping); m=pair_metrics(base,rank,min(5,len(rank)),ctx,mapping)
    rb={x:i+1 for i,x in enumerate(base)}; rh={x:i+1 for i,x in enumerate(rank)}
    unused=[x for x in rank if x not in ctx['seen'] and mapping[x] in ctx['oldservers']]
    others=[x for x in rank if x not in ctx['seen'] and mapping[x] not in ctx['oldservers']]
    m.update(hit1=float(bool(set(rank[:1])&ctx['refs'])),base_hit1=float(bool(set(base[:1])&ctx['refs'])),
        old_unused_promotion=float(np.mean([rb[x]-rh[x] for x in unused])) if unused else np.nan,
        other_unused_promotion=float(np.mean([rb[x]-rh[x] for x in others])) if others else np.nan,
        spillover_eligible=bool(unused and others))
    m['spillover_difference']=m['old_unused_promotion']-m['other_unused_promotion']
    return m

def run(cfg,name):
    out=start('exp14',name,cfg); tasks,schemas,samples=inputs(); _,mapping,_=catalog(); tok=Tokens(); dense=CachedDense(cfg)
    tids=sorted(tasks,key=lambda t:hashed('phase3-mechanism-fixed',t))[:cfg['mechanism_task_limit']]
    dump(out/'panel.json',tids)
    rows=[]; audits=[]
    for ti,tid in enumerate(tids):
        t=tasks[tid]; ids=sorted(t['enabled_tools']); steps=[s for (taskid,_),s in samples.items() if taskid==tid]
        for seed in cfg['mapping_seeds']:
            all_displays=[representations(ids,schemas,mapping,seed,tid,n,'explicit_fields')[0] for n in ['N0','N1','N2','N3','N4','N5','N6']]
            visible={}
            for s in steps:
                kept=[]
                for b in reversed(t['batches'][:s['step_id']]):
                    for c in reversed(b['calls']):
                        trial=[c['name']]+kept
                        if all(tok.n('\n'.join(d[x] for x in trial))<=cfg['budgets']['I'] for d in all_displays): kept=trial
                visible[s['step_id']]=kept
            for mode in cfg.get('name_modes',['explicit_fields','audited_reference_replacement']):
                for n in ['N0','N1','N2','N3','N4','N5','N6']:
                    display,texts,tools,assigned,replacements,residuals=representations(ids,schemas,mapping,seed,tid,n,mode)
                    lib=Library(ids,texts,dense,cfg); plans=[]
                    for s in steps:
                        history=t['batches'][:s['step_id']]; q=replace_identity_mentions(t['user_query'],replacements)
                        values,fa=components(history,cfg['budgets'],tok)
                        values['A']=replace_identity_mentions(values['A'],replacements); values['O']=replace_identity_mentions(values['O'],replacements)
                        # Exact record set held fixed across all seven name views.
                        values['I']='\n'.join(display[x] for x in visible[s['step_id']])
                        for cond in ['F011','F111']:
                            text=render(q,values,cond); plans.append((s,cond,text,values,fa))
                    vectors=dense.query([p[2] for p in plans]); baselines={}
                    for (s,cond,text,values,fa),v in zip(plans,vectors):
                        if tok.n(INSTRUCTION+text,True)>512: raise ValueError('Unexpected query truncation')
                        bm,bge=lib.score(text,v); scores={'bm25':bm,'bge':bge,'hybrid':rrf([bm,bge],cfg['rrf_k'])}
                        rankings={r:[ids[i] for i in order(score)] for r,score in scores.items()}
                        if cond=='F011': baselines[s['step_id']]=rankings
                        for router,rank in rankings.items():
                            rows.append(dict(task_id=tid,step_id=s['step_id'],router=router,representation=n,mode=mode,mapping_seed=seed,condition=cond,subgroup=s['switch_subgroup'],ranking=rank,**metrics(rank,baselines[s['step_id']][router],s,t,mapping)))
                        audits.append(dict(task_id=tid,step_id=s['step_id'],representation=n,mode=mode,mapping_seed=seed,condition=cond,input_text=text,input_sha=hashed(text),input_tokens=tok.n(INSTRUCTION+text,True),menu_sha=hashed(texts),residual_server_mentions_in_docs=residuals,visible_identity_text=values['I'],visible_native_records=visible[s['step_id']],state_sha=hashed(values['A'],values['O'])))
                    with (out/'menus.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(dict(task_id=tid,representation=n,mode=mode,mapping_seed=seed,ids=ids,texts=texts,display=display),ensure_ascii=False)+'\n')
            # Orthogonal split identity and grouping controls on same explicit-field documents.
            for grouping in (['true','random'] if cfg.get('run_split_controls',True) else []):
                display,texts,tools,assigned,replacements,residuals=representations(ids,schemas,mapping,seed,tid,'N6','explicit_fields',grouping)
                lib=Library(ids,texts,dense,cfg); plans=[]
                for s in steps:
                    values,_=components(t['batches'][:s['step_id']],cfg['budgets'],tok); old=s['previous_tools'][0]
                    base=render(t['user_query'],dict(values,I=''),'F011'); basev=dense.query([base])[0]; bm,ds=lib.score(base,basev)
                    candidate=control_ids(ids,schemas,mapping,s,[ids[i] for i in order(ds)])
                    options={'no_identity':'','server_only':assigned[old],'tool_only':tools[old],'server_and_tool':display[old],
                        'matched_server':assigned[candidate] if candidate else '', 'matched_tool':tools[candidate] if candidate else '', 'placeholder':tok.filler(tok.n(display[old]))}
                    for cond,identity in options.items():
                        text=render(t['user_query'],dict(values,I=identity),'F111');plans.append((s,cond,text,candidate))
                vs=dense.query([p[2] for p in plans]); bases={}
                for (s,cond,text,candidate),v in zip(plans,vs):
                    bm,ds=lib.score(text,v); scores={'bm25':bm,'bge':ds,'hybrid':rrf([bm,ds],cfg['rrf_k'])}
                    ranking={r:[ids[i] for i in order(score)] for r,score in scores.items()}
                    if cond=='no_identity': bases[s['step_id']]=ranking
                    for router,rank in ranking.items():
                        rows.append(dict(task_id=tid,step_id=s['step_id'],router=router,representation='split_'+grouping,mode='explicit_fields',mapping_seed=seed,condition=cond,subgroup=s['switch_subgroup'],ranking=rank,matched_control=candidate,**metrics(rank,bases[s['step_id']][router],s,t,mapping)))
                    audits.append(dict(task_id=tid,step_id=s['step_id'],representation='split_'+grouping,mode='explicit_fields',mapping_seed=seed,condition=cond,input_text=text,input_sha=hashed(text),input_tokens=tok.n(INSTRUCTION+text,True),menu_sha=hashed(texts)))
        dense.save(); logging.info('Tasks %d/%d rows %d',ti+1,len(tids),len(rows))
    f=pd.DataFrame(rows); pd.DataFrame(audits).to_parquet(out/'input_audit.parquet',index=False)
    averaged=f.groupby(['task_id','step_id','router','representation','mode','condition','subgroup']).mean(numeric_only=True).reset_index()
    summ=[]; cis=[]; keys=['router','representation','mode','condition','subgroup']
    ms=['base_hit','history_hit','delta_hit','delta_server_hit','harm','gain','server_exclusion','crowd_server','old_unused_promotion','spillover_difference','hit1','base_hit1']
    for vs,g in averaged.groupby(keys):
        info=dict(zip(keys,vs)); summ.append(dict(**info,n=len(g),n_tasks=g.task_id.nunique(),**g[ms].mean().to_dict()))
        if info['condition'] in ['F111','server_only','tool_only','server_and_tool','matched_server','matched_tool','placeholder']:
            for metric in ['delta_hit','delta_server_hit','spillover_difference','crowd_server']:
                cis.append(dict(**info,metric=metric,**estimate(g,g[metric],cfg)))
    finish(out,f,pd.DataFrame(summ),pd.DataFrame(cis),dict(status='completed',tasks=len(tids),steps=averaged[['task_id','step_id']].drop_duplicates().shape[0],mapping_seeds=cfg['mapping_seeds'],interpretation='All comparisons exploratory; ID strings are retrieval features, not cognitive evidence',P4='not executed: no independent blinded human annotation'))
    return out

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--config',default=str(CFG));p.add_argument('--name',default='main_v1');a=p.parse_args();run(load(a.config),a.name)
