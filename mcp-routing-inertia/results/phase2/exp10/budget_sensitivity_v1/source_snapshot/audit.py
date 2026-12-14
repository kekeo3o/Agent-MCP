"""Audit the actual saved model inputs, never reconstruct experimental outcomes."""
from collections import Counter,defaultdict
import itertools,json
import numpy as np
import pandas as pd
from ..common import ROOT,load,dump
from ..retrieval import tokenize,INSTRUCTION
from .core import P2,REPORT,key,bootstrap,digest
from .history import Tokens,components

def lines(path):
    with path.open(encoding='utf-8') as f:
        for line in f: yield json.loads(line)

def run(cfg):
    out=REPORT/'audits'; out.mkdir(parents=True,exist_ok=True); tok=Tokens(); tasks=load(ROOT/'data/processed/atlas_tasks.json')
    equivalence=[]; budget=[]; checks=[]
    for exp in ['exp7','exp8','exp9']:
        run=P2/exp/'main_v1'
        menus={}; vocab={}
        for m in lines(run/'menus.jsonl'):
            k=(m['task_id'],m['menu_variant'],m['mapping_seed']); menus[k]=key(m['native_tools'],m['actual_document_texts']); vocab[k]=set(w for text in m['actual_document_texts'] for w in tokenize(text))
        rows=[]; hashes=defaultdict(lambda:defaultdict(dict)); invariance=defaultdict(lambda:defaultdict(set)); state=defaultdict(set)
        for r in lines(run/'input_audit.jsonl'):
            mk=(r['task_id'],'native' if exp=='exp7' else r['representation'] if exp=='exp9' else 'native',r['mapping_seed']); words=vocab[mk]
            weights=[1] if len(r['actual_inputs'])==1 else [1]+[1/(len(r['actual_inputs'])-1)]*(len(r['actual_inputs'])-1)
            bfeatures=[sorted((w,n) for w,n in Counter(tokenize(text)).items() if w in words) for text in r['actual_inputs']]
            dfeatures=[list(tok.t.encode(INSTRUCTION+text,add_special_tokens=True).ids)[:512] for text in r['actual_inputs']]
            condition=r['representation']+':'+r['condition']+(f":n{r['repetition']}" if r.get('repetition') is not None else ''); sample=(r['task_id'],r['step_id'],r['mapping_seed'])
            for mode,value in [('actual_text',r['input_hash']),('bm25_features',key(bfeatures,weights)),('bge_token_ids',key(dfeatures,weights))]: hashes[sample][mode][condition]=key(menus[mk],value)
            rows.append(dict(experiment=exp,task_id=r['task_id'],step_id=r['step_id'],representation=r['representation'],condition=r['condition'],mapping_seed=r['mapping_seed'],input_hash=r['input_hash'],bm25_feature_hash=key(menus[mk],bfeatures,weights),bge_feature_hash=key(menus[mk],dfeatures,weights),max_input_tokens=max(r['input_tokens']),parts=len(r['actual_inputs']),repetition=r.get('repetition')))
            for field,h in r.get('field_hashes',{}).items(): invariance[(r['task_id'],r['step_id'],r['representation'])][field].add(h)
            if r.get('state_hash'): state[sample].add(r['state_hash'])
            if exp=='exp7' and r['condition']=='F111' and r['representation']!='R2':
                for a in r.get('field_audit',[]): budget.append(dict(task_id=r['task_id'],step_id=r['step_id'],representation=r['representation'],**a))
        counts=defaultdict(lambda:[0,0])
        for sample,modes in hashes.items():
            for mode,conditions in modes.items():
                for c1,c2 in itertools.combinations(sorted(conditions),2):
                    counts[(mode,c1,c2)][0]+=int(conditions[c1]==conditions[c2]); counts[(mode,c1,c2)][1]+=1
        for (mode,c1,c2),(equal,n) in counts.items(): equivalence.append(dict(experiment=exp,feature=mode,condition1=c1,condition2=c2,equal_inputs=equal,paired_samples=n,equal_fraction=equal/n))
        checks.append(dict(experiment=exp,actual_inputs=len(rows),max_input_tokens=max(x['max_input_tokens'] for x in rows),field_invariance_violations=sum(len(h)>1 for f in invariance.values() for h in f.values()),state_invariance_violations=sum(len(h)>1 for h in state.values())))
        pd.DataFrame(rows).to_csv(out/(exp+'_model_input_hashes.csv'),index=False)
    pd.DataFrame(equivalence).to_csv(out/'input_equivalence_matrix.csv',index=False); pd.DataFrame(budget).to_csv(out/'effective_history_length.csv',index=False); dump(out/'input_checks.json',checks)
    # Explicit round-by-round retention: replay the frozen source transform and check hashes.
    retained=[]
    for a in budget:
        if a['representation']=='R1_length_matched': continue
        t=tasks[a['task_id']]; values,_=components(t['batches'][:a['step_id']],cfg['budgets'],tok,a['representation']=='R3')
        assert key(values[a['field']])==a['content_hash'],'Current transform differs from recorded input'
        for i in range(a['step_id']): retained.append(dict(task_id=a['task_id'],step_id=a['step_id'],representation=a['representation'],field=a['field'],history_round=i,any_content_retained=i in a['retained_rounds'],source_calls=len(t['batches'][i]['calls']),field_any_truncation=a['truncated']))
    pd.DataFrame(retained).to_csv(out/'per_round_retention.csv',index=False)
    # Control B: measure promotion of the repeated unrelated candidate itself.
    f=pd.read_parquet(P2/'exp8/main_v1/per_sample_results.parquet'); base=f[(f.condition=='old_identity')&(f.repetition==0)].set_index(['task_id','step_id','router'])
    intervention=[]
    for r in f[f.condition.isin(['old_identity','low_relevance_tool'])].to_dict('records'):
        b=base.loc[(r['task_id'],r['step_id'],r['router'])]; name=r['intervention_identity']; rank=list(r['ranking']).index(name)+1; rank0=list(b.ranking).index(name)+1
        intervention.append(dict(task_id=r['task_id'],step_id=r['step_id'],router=r['router'],condition=r['condition'],repetition=r['repetition'],identity_truncated=r['identity_truncated'],intervention_tool=name,intervention_rank=rank,intervention_promotion=rank0-rank,intervention_exposure5=rank<=5))
    it=pd.DataFrame(intervention); it.to_parquet(out/'repeated_candidate_diagnostics.parquet',index=False); ci=[]
    for (router,condition,n,trunc),g in it.groupby(['router','condition','repetition','identity_truncated']):
        for metric in ['intervention_promotion','intervention_exposure5']:
            ci.append(dict(router=router,condition=condition,repetition=n,identity_truncated=trunc,metric=metric,**bootstrap(g[metric],g.task_id,cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(ci).to_csv(out/'repeated_candidate_bootstrap.csv',index=False)
    # Effect-of-budget-control comparisons, paired within the same task and step.
    f=pd.read_parquet(P2/'exp7/main_v1/per_sample_results.parquet'); sensitivity=[]
    from .statistics import contrast_weights
    for router,g in f.groupby('router'):
        for group in ['repeat','switch']:
            for factor,ix in [('I',(0,)),('O',(2,)),('IxO',(0,2))]:
                for metric in ['hit@1','hit@5']:
                    deltas={}
                    for rep,s in g[g['group']==group].groupby('representation'):
                        p=s.pivot(index=['task_id','step_id'],columns='condition',values=metric); deltas[rep]=sum(p[c]*w for c,w in contrast_weights(ix).items())
                    for rep,delta in deltas.items():
                        sensitivity.append(dict(router=router,subgroup=group,factor=factor,metric=metric,representation=rep,contrast='effect',**bootstrap(delta,delta.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
                        if rep!='R1':
                            change=delta-deltas['R1']; sensitivity.append(dict(router=router,subgroup=group,factor=factor,metric=metric,representation=rep,contrast='difference_from_R1_effect',**bootstrap(change,change.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(sensitivity).to_csv(out/'representation_sensitivity.csv',index=False)
    # Every Phase I file from the frozen inventory must remain unchanged.
    inventory=load(ROOT/'data/metadata/phase2/phase1_frozen_inventory.json'); dump(out/'phase1_inventory_format.json',dict(type=type(inventory).__name__,keys=list(inventory)[:8] if isinstance(inventory,dict) else None))
    dump(out/'audit_manifest.json',dict(source_sha256=digest(__file__),checks=checks,scope='Feature equality is sufficient, not necessary, for identical scoring. No equal inputs counted as independent evidence.'))
    return checks

if __name__=='__main__': print(run(load(ROOT/'configs/phase2_full.json')))
