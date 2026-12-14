"""Strict evaluation of actual stronger-model outputs. No fabricated tail ranks."""
import hashlib
import json
import logging
import shutil
import numpy as np
import pandas as pd
from .common import ROOT,REPORT,CFG,load,dump,inputs,catalog,estimate,holm

def parse(text,allowed,k):
    normalized=text.strip();normalization='none'
    if normalized.startswith('```') and normalized.endswith('```'):
        normalized='\n'.join(normalized.splitlines()[1:-1]);normalization='one_markdown_fence'
    try:d=json.loads(normalized)
    except Exception:return [],False,['json_parse'],normalization
    ids=d.get('ranked_tool_ids') if isinstance(d,dict) else None
    if not isinstance(ids,list) or not all(isinstance(x,str) for x in ids):return [],False,['schema'],normalization
    reasons=[]
    if len(ids)!=k:reasons.append('wrong_count')
    if len(set(ids))!=len(ids):reasons.append('duplicate_ids')
    if not set(ids)<=set(allowed):reasons.append('unknown_ids')
    return ids,not reasons,reasons,normalization

def visibility(rank,refs,oldservers,targetservers,mapping,k,valid=True):
    if not valid:return dict(hit=0,server_hit=0,old_share=np.nan,unique_servers=np.nan,hhi=np.nan)
    top=rank[:k];servers=[mapping[t] for t in top];counts=pd.Series(servers).value_counts().to_numpy()
    return dict(hit=float(bool(set(top)&set(refs))),server_hit=float(any(x in targetservers for x in servers)),old_share=sum(x in oldservers for x in servers)/k,unique_servers=len(counts),hhi=float(np.sum((counts/k)**2)))

def evaluate(model_slug,run_name,metadata_name,protocol=None,conditions=None,experiment='exp15',mapping_override=None):
    out=ROOT/'results/phase3'/experiment/model_slug/run_name
    outputs=out/'outputs.jsonl'
    if not outputs.exists() or not (out/'completion.json').exists() or load(out/'completion.json')['status']!='completed':raise RuntimeError('Actual completed output required before evaluation')
    mapping=mapping_override if mapping_override is not None else catalog()[1];metadata=load(ROOT/'data/processed/phase3/llm'/metadata_name)
    if protocol is None:
        conditions=conditions or ['G0_no_history','G1_identity','G2_arguments_observations','G3_full_history']
        metadata=[m for m in metadata if 'protocol' not in m and m['condition'] in conditions]
    else:metadata=[m for m in metadata if m.get('protocol')==protocol]
    by={}
    for m in metadata:by.setdefault(m['job_id'],[]).append(m)
    raw=[json.loads(l) for l in outputs.read_text(encoding='utf8').splitlines()];rows=[]
    for r in raw:
        if r['job_id'] not in by:continue
        for m in by[r['job_id']]:
            inv={v:k for k,v in m['candidate_mapping'].items()};k=min(10,len(inv)) if protocol!='legacy_top5_free' else 5
            ids,valid,errors,norm=parse(r['raw_output'],inv,k)
            if r.get('error'):valid=False;errors=errors+['inference_error']
            rank=[inv[i] for i in ids] if valid else [];pos={t:i+1 for i,t in enumerate(rank)};oldservers={mapping[t] for t in m['previous_tools']};targets={mapping[t] for t in m['reference_tools']};row=dict(**m,model=model_slug,valid=valid,invalid_reasons=errors,normalization=norm,ranking=rank,raw_output=r['raw_output'],reference_rank=min((pos[t] for t in m['reference_tools'] if t in pos),default=None),output_k=k,cache_hit=r.get('cache_hit',False),prompt_tokens=r.get('prompt_tokens'),completion_tokens=r.get('completion_tokens'),latency_seconds=r['latency_seconds'],amortized_latency_seconds=r.get('amortized_latency_seconds'),actual_physical_gpu=r.get('physical_gpu'),source_run=run_name,shared_payload_evaluation=len(by[r['job_id']])>1)
            row['candidate_mapping_json']=json.dumps(row.pop('candidate_mapping'),sort_keys=True)
            if 'server_mapping' in row:row['server_mapping_json']=json.dumps(row.pop('server_mapping'),sort_keys=True)
            for kval in [1,3,5,10]:
                if kval>k and k<len(inv):continue
                effective=min(kval,len(inv));v=visibility(rank,m['reference_tools'],oldservers,targets,mapping,effective,valid)
                row.update({f'{key}@{kval}':value for key,value in v.items()})
            rows.append(row)
    f=pd.DataFrame(rows)
    if len(f)!=len(metadata):raise ValueError(f'Missing or duplicate evaluations: rows={len(f)}, expected={len(metadata)}')
    target=out/('evaluated_'+protocol+'.parquet' if protocol else 'per_sample_results.parquet');f.to_parquet(target,index=False)
    keys=['model','condition','subgroup'];metrics=[c for c in f if '@' in c or c in ['valid','latency_seconds','amortized_latency_seconds','prompt_tokens','completion_tokens']];summary=[]
    for vals,g in f.groupby(keys):summary.append(dict(zip(keys,vals),attempts=len(g),n_steps=len(g[['task_id','step_id']].drop_duplicates()),n_tasks=g.task_id.nunique(),**g[metrics].mean().to_dict()))
    pd.DataFrame(summary).to_csv(out/('summary_'+protocol+'.csv' if protocol else 'summary.csv'),index=False)
    if protocol is None:
        dump(out/'metrics.json',dict(status='completed',evaluation_rows=len(f),steps=len(f[['task_id','step_id']].drop_duplicates()),tasks=f.task_id.nunique(),valid_outputs=int(f.valid.sum()),invalid_outputs=int((~f.valid).sum()),note='Evaluation rows include menu permutations and matched history conditions, not independent trials'))
    return f

def analyze_frames(model_slug,frames,cfg,analysis_name='combined_analysis',experiment='exp15',mapping_override=None):
    out=ROOT/'results/phase3'/experiment/model_slug/analysis_name
    if (out/'run_config.json').exists():raise FileExistsError('Immutable analysis exists')
    out.mkdir(parents=True,exist_ok=True);f=pd.concat(frames,ignore_index=True)
    snapshot=out/'source_snapshot';snapshot.mkdir();shutil.copyfile(__file__,snapshot/'generative_analysis.py')
    if f.duplicated(['task_id','step_id','menu_seed','condition']).any():raise ValueError('Overlapping panels cannot be double-counted')
    mapping=mapping_override if mapping_override is not None else catalog()[1];pairs=[];by={c:g.set_index(['task_id','step_id','menu_seed']) for c,g in f.groupby('condition')}
    for low,high in [('G0_no_history','G1_identity'),('G2_arguments_observations','G3_full_history')]:
        for ix,b in by[low].iterrows():
            h=by[high].loc[ix];valid=bool(b.valid and h.valid);br=list(b.ranking);hr=list(h.ranking);oldservers={mapping[t] for t in b.previous_tools};targets={mapping[t] for t in b.reference_tools};seen=set(b.seen_tools);menu=set(json.loads(b.candidate_mapping_json));old_unused={t for t in menu if t not in seen and mapping[t] in oldservers};other_unused={t for t in menu if t not in seen and mapping[t] not in oldservers};rb={t:i+1 for i,t in enumerate(br)};rh={t:i+1 for i,t in enumerate(hr)}
            def promotion(t):
                if t in rb and t in rh:return rh[t]<rb[t]
                if t not in rb and t in rh:return True
                if t in rb and t not in rh:return False
                return None
            row=dict(task_id=ix[0],step_id=ix[1],menu_seed=ix[2],model=model_slug,subgroup=b.subgroup,pair=low+'->'+high,valid_pair=valid,old_unused_count=len(old_unused),other_unused_count=len(other_unused))
            for k in [1,3,5,10]:
                if f'hit@{k}' not in b or f'hit@{k}' not in h:continue
                effective=min(k,len(menu));entrants=(set(hr[:effective])-set(br[:effective])) if valid else set();new_old=entrants&old_unused;new_other=entrants&other_unused
                row.update({f'base_hit@{k}':b[f'hit@{k}'],f'history_hit@{k}':h[f'hit@{k}'],f'delta_hit@{k}':h[f'hit@{k}']-b[f'hit@{k}'],f'gain@{k}':float(h[f'hit@{k}']>b[f'hit@{k}']),f'harm@{k}':float(h[f'hit@{k}']<b[f'hit@{k}']),f'delta_server_hit@{k}':h[f'server_hit@{k}']-b[f'server_hit@{k}'],f'server_exit@{k}_observed':float(valid and b[f'server_hit@{k}'] and not h[f'server_hit@{k}']),f'unused_old_new_count@{k}':len(new_old) if valid else np.nan,f'crowd_server@{k}_observed':float(valid and bool(new_old) and b[f'server_hit@{k}'] and not h[f'server_hit@{k}'])})
                row.update({f'base_server_hit@{k}':b[f'server_hit@{k}'],f'history_server_hit@{k}':h[f'server_hit@{k}'],
                    f'unused_other_new_count@{k}':len(new_other) if valid else np.nan,
                    f'unused_old_entry_fraction@{k}':len(new_old)/len(old_unused) if valid and old_unused else np.nan,
                    f'unused_other_entry_fraction@{k}':len(new_other)/len(other_unused) if valid and other_unused else np.nan})
                row[f'unused_entry_fraction_difference@{k}']=row[f'unused_old_entry_fraction@{k}']-row[f'unused_other_entry_fraction@{k}']
                for metric in ['old_share','unique_servers','hhi']:
                    row.update({f'base_{metric}@{k}':b[f'{metric}@{k}'],f'history_{metric}@{k}':h[f'{metric}@{k}'],f'delta_{metric}@{k}':h[f'{metric}@{k}']-b[f'{metric}@{k}']})
            row['unused_old_promotion_observed_lower_bound']=np.mean([promotion(t) is True for t in old_unused]) if valid and old_unused else np.nan
            row['unused_old_promotion_unknown_fraction']=np.mean([promotion(t) is None for t in old_unused]) if valid and old_unused else np.nan
            row['unused_other_promotion_observed_lower_bound']=np.mean([promotion(t) is True for t in other_unused]) if valid and other_unused else np.nan
            row['unused_other_promotion_unknown_fraction']=np.mean([promotion(t) is None for t in other_unused]) if valid and other_unused else np.nan
            row['unused_promotion_lower_bound_difference']=row['unused_old_promotion_observed_lower_bound']-row['unused_other_promotion_observed_lower_bound']
            pairs.append(row)
    p=pd.DataFrame(pairs);p.to_parquet(out/'identity_pairs.parquet',index=False);avg=p.groupby(['task_id','step_id','model','subgroup']).mean(numeric_only=True).reset_index();avg.to_parquet(out/'per_sample_results.parquet',index=False);ci=[]
    metrics=[c for c in avg if c not in ['task_id','step_id','model','subgroup','menu_seed']]
    for subgroup,g in avg.groupby('subgroup'):
        for metric in metrics:ci.append(dict(model=model_slug,subgroup=subgroup,metric=metric,**estimate(g,g[metric],cfg)))
    ci=pd.DataFrame(ci);ci.to_csv(out/'bootstrap_ci.csv',index=False)
    wide=avg[avg.subgroup.isin(['switch_same_server','switch_across_servers'])].groupby(['task_id','subgroup'])['delta_hit@5'].mean().unstack().dropna();v=wide.switch_across_servers-wide.switch_same_server
    within=dict(model=model_slug,metric='within_task_cross_minus_same_hit5',**estimate(pd.DataFrame({'task_id':v.index}),v.to_numpy(),cfg));pd.DataFrame([within]).to_csv(out/'within_task_effect.csv',index=False)
    avg.groupby(['model','subgroup'])[metrics].mean().to_csv(out/'summary.csv');dump(out/'metrics.json',dict(status='completed',steps=len(avg),tasks=avg.task_id.nunique(),within_task_both_switch_types=len(wide),ranking='Top10 censored except menus<=10. No assigned rank for unseen tools.',main_comparison='two fixed A/O backgrounds; first mean menu seeds and backgrounds within each step',invalid_policy='reference/server matching scores zero; rank/exposure diagnostics conditional or lower bounds with unknown counts',within_task=within))
    files=[ROOT/'results/phase3'/experiment/model_slug/run/'outputs.jsonl' for run in sorted(set(f.source_run))]
    dump(out/'run_config.json',dict(config=cfg,input_files=[dict(path=str(path.relative_to(ROOT)),sha256=hashlib.sha256(path.read_bytes()).hexdigest()) for path in files],analysis_source_sha256=__import__('hashlib').sha256(__import__('pathlib').Path(__file__).read_bytes()).hexdigest(),primary_family='5 endpoints per prespecified stronger model, global Holm after both available; no family selection by outcomes'))
    (out/'execution.log').write_text('Analyzed actual completed outputs; no inference or label-informed input construction.\n')
    return avg,ci

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('--model',default='qwen3_8b');ap.add_argument('--analysis-tag',default='');args=ap.parse_args()
    frames=[]
    for run,metadata in [('common300_v1','local_evaluation_metadata.json'),('extension200_v1','extension_local_metadata.json')]:
        path=ROOT/'results/phase3/exp15'/args.model/run/'per_sample_results.parquet'
        frames.append(pd.read_parquet(path) if path.exists() else evaluate(args.model,run,metadata))
    analyze_frames(args.model,[frames[0]],load(CFG),'common300_analysis'+args.analysis_tag);analyze_frames(args.model,frames,load(CFG),'combined_analysis'+args.analysis_tag)
