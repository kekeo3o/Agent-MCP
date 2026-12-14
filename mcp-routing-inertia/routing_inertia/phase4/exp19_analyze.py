"""Strict frozen Exp19 analysis: all attempts, paired visibility and task clusters."""
import collections,json,shutil
import numpy as np
import pandas as pd
from .common import ROOT,DATA,REPORT,load,dump,start,h,sha
from ..phase2.core import bootstrap,holm
from ..phase3.generative_analysis import parse

def evaluate(model,metadata,raw):
 output={r['job_id']:r for r in raw};assert len(output)==len(raw);assert set(output)=={m['job_id'] for m in metadata},'Missing or extra generation IDs';counts=collections.Counter(m['job_id'] for m in metadata);rows=[]
 for m in metadata:
  r=output[m['job_id']];mapping=m['candidate_mapping'];inverse={v:k for k,v in mapping.items()};ids,valid,reasons,norm=parse(r['raw_output'],set(mapping.values()),min(10,len(mapping)))
  if r.get('error'):valid=False;reasons.append('inference_error')
  ranking=[inverse[i] for i in ids] if valid else [];positions={t:i+1 for i,t in enumerate(ranking)};oldservers={m['server_mapping'][t] for t in m['previous_tools']};targets={m['server_mapping'][t] for t in m['reference_tools']};row={k:v for k,v in m.items() if k not in ['candidate_mapping','server_mapping']}
  row.update(model=model,valid=bool(valid),invalid_reasons_json=json.dumps(reasons),ranking=ranking,candidate_mapping_json=json.dumps(mapping,sort_keys=True),server_mapping_json=json.dumps(m['server_mapping'],sort_keys=True),menu_size=len(mapping),reference_rank_top10=min((positions[t] for t in m['reference_tools'] if t in positions),default=None),shared_payload_evaluations=counts[m['job_id']],raw_output=r['raw_output'],prompt_tokens=r['prompt_tokens'],completion_tokens=r['completion_tokens'],physical_gpu=r.get('physical_gpu'),producer_pid=r.get('producer_pid'),amortized_latency_seconds=r.get('amortized_latency_seconds'))
  for k in [1,3,5,10]:
   effective=min(k,len(mapping));top=ranking[:effective];covered=set(top)&set(m['reference_tools']);server_top=[m['server_mapping'][t] for t in top]
   row.update({f'hit@{k}':float(bool(covered)),f'recall@{k}':len(covered)/len(m['reference_tools']),f'mrr@{k}':1/min(positions[t] for t in covered) if covered else 0.,f'server_hit@{k}':float(any(s in targets for s in server_top)),f'old_server_share@{k}':sum(s in oldservers for s in server_top)/effective if valid else np.nan})
  rows.append(row)
 return pd.DataFrame(rows)

def pairs(frame):
 indexed=frame.set_index(['task_id','step_id','menu_seed','condition']);result=[]
 for (tid,step,seed),g in frame.groupby(['task_id','step_id','menu_seed']):
  for background,b,c in [('no_AO','E19-00','E19-10'),('AO','E19-01','E19-11')]:
   base=indexed.loc[(tid,step,seed,b)];hist=indexed.loc[(tid,step,seed,c)];mapping=json.loads(base.server_mapping_json);candidate=json.loads(base.candidate_mapping_json);seen=set(base.seen_tools);oldservers={mapping[t] for t in base.previous_tools};old_unused={t for t in candidate if t not in seen and mapping[t] in oldservers};other_unused={t for t in candidate if t not in seen and mapping[t] not in oldservers};both_valid=bool(base.valid and hist.valid)
   row=dict(task_id=tid,step_id=step,group=base.group,model=base.model,menu_seed=seed,background=background,base_condition=b,identity_condition=c,both_valid=both_valid,menu_size=len(candidate),baseline_ranking_json=json.dumps(list(base.ranking)),identity_ranking_json=json.dumps(list(hist.ranking)),reference_tools_json=json.dumps(list(base.reference_tools)),previous_tools_json=json.dumps(list(base.previous_tools)),seen_tools_json=json.dumps(list(base.seen_tools)),candidate_mapping_json=base.candidate_mapping_json,server_mapping_json=base.server_mapping_json)
   for k in [1,3,5,10]:
    low=set(base.ranking[:k]);high=set(hist.ranking[:k]);new_old=(high-low)&old_unused;new_other=(high-low)&other_unused
    row.update({f'base_hit@{k}':base[f'hit@{k}'],f'identity_hit@{k}':hist[f'hit@{k}'],f'delta_hit@{k}':hist[f'hit@{k}']-base[f'hit@{k}'],f'gain@{k}':float(base[f'hit@{k}']==0 and hist[f'hit@{k}']==1),f'harm@{k}':float(base[f'hit@{k}']==1 and hist[f'hit@{k}']==0),f'base_server_hit@{k}':base[f'server_hit@{k}'],f'identity_server_hit@{k}':hist[f'server_hit@{k}'],f'delta_server_hit@{k}':hist[f'server_hit@{k}']-base[f'server_hit@{k}'],f'server_exit@{k}':float(base[f'server_hit@{k}']==1 and hist[f'server_hit@{k}']==0) if both_valid else np.nan,f'server_gain@{k}':float(base[f'server_hit@{k}']==0 and hist[f'server_hit@{k}']==1) if both_valid else np.nan,f'unused_old_new_count@{k}':len(new_old) if both_valid else np.nan,f'unused_other_new_count@{k}':len(new_other) if both_valid else np.nan,f'unused_old_entry_fraction@{k}':len(new_old)/len(old_unused) if both_valid and old_unused else np.nan,f'unused_other_entry_fraction@{k}':len(new_other)/len(other_unused) if both_valid and other_unused else np.nan,f'base_mrr@{k}':base[f'mrr@{k}'],f'identity_mrr@{k}':hist[f'mrr@{k}'],f'delta_mrr@{k}':hist[f'mrr@{k}']-base[f'mrr@{k}']})
   result.append(row)
 return pd.DataFrame(result)

def estimate(frame,metric,cfg):return bootstrap(frame[metric].to_numpy(dtype=float),frame.task_id.to_numpy(),cfg['bootstrap_repeats'],cfg['seed'])

def run():
 cfg=load(ROOT/'configs/phase4_frozen_v1.json');out=start('exp19','analysis_v1',cfg);metadata=load(DATA/'exp19/formal700_metadata.json');frames=[];paired=[];raw_sources=[]
 for model in cfg['models']:
  source=ROOT/'results/phase4/exp19'/model/'formal700_v1';assert load(source/'completion.json')['status']=='completed';raw=[json.loads(s) for s in (source/'raw_outputs.jsonl').read_text(encoding='utf8').splitlines()];frame=evaluate(model,metadata,raw);frames.append(frame);paired.append(pairs(frame));raw_sources.append(dict(model=model,path=str((source/'raw_outputs.jsonl').relative_to(ROOT)),sha256=sha(source/'raw_outputs.jsonl')))
  with (out/'raw_outputs.jsonl').open('a',encoding='utf8') as f:
   for record in raw:f.write(json.dumps(dict(model=model,**record),ensure_ascii=True)+'\n')
 frame=pd.concat(frames,ignore_index=True);pair=pd.concat(paired,ignore_index=True);frame.to_parquet(out/'per_sample_results.parquet',index=False);pair.to_parquet(out/'identity_pairs.parquet',index=False);pair.to_csv(out/'candidate_exit_gain.csv',index=False);metrics=[c for c in pair if '@' in c];ci=[];summary=[];averages=[];primary=[]
 for population,data in [('all_attempts',pair),('valid_only',pair[pair.both_valid])]:
  avg=data.groupby(['task_id','step_id','model','group'])[metrics].mean().reset_index();averages.append(avg.assign(population=population))
  for (model,group),g in avg.groupby(['model','group']):
   summary.append(dict(population=population,model=model,group=group,n_steps=len(g),n_tasks=g.task_id.nunique(),**g[metrics].mean().to_dict()))
   for metric in metrics:ci.append(dict(population=population,model=model,group=group,metric=metric,**estimate(g,metric,cfg)))
  if population=='all_attempts':
   for model,g in avg.groupby('model'):
    wide=g[g.group.isin(['cross','same'])].pivot(index='task_id',columns='group',values='delta_hit@5').dropna();v=wide.cross-wide.same;entry=dict(model=model,group='within_task',metric='cross_minus_same_hit5',**bootstrap(v.to_numpy(),v.index.to_numpy(),cfg['bootstrap_repeats'],cfg['seed']));primary.append(entry);pd.DataFrame([entry]).to_csv(out/f'within_task_{model}.csv',index=False)
 ci=pd.DataFrame(ci);summary=pd.DataFrame(summary);avg=pd.concat(averages,ignore_index=True);avg.to_parquet(out/'step_effects.parquet',index=False);ci.to_csv(out/'bootstrap_ci.csv',index=False);summary.to_csv(out/'summary.csv',index=False)
 for model in cfg['models']:
  for group,metric in [('cross','delta_hit@5'),('cross','delta_server_hit@5'),('repeat','delta_hit@5')]:primary.append(ci[(ci.population=='all_attempts')&(ci.model==model)&(ci.group==group)&(ci.metric==metric)].iloc[0].to_dict())
 primary=pd.DataFrame(primary);primary['family']='frozen8';assert len(primary)==8;holm(primary).to_csv(out/'primary_holm.csv',index=False)
 bybackground=pair.groupby(['model','group','background'])[metrics].mean().reset_index();bybackground.to_csv(out/'background_effects.csv',index=False)
 numeric=[c for c in frame if '@' in c];exposure=frame.groupby(['model','group','condition'])[numeric].mean().reset_index();exposure.to_csv(out/'server_exposure.csv',index=False)
 audit=frame.assign(task_step=frame.task_id.astype(str)+'::'+frame.step_id.astype(str)).groupby(['model','group']).agg(evaluation_rows=('valid','size'),valid_evaluation_rows=('valid','sum'),steps=('task_step','nunique'),tasks=('task_id','nunique'),unique_generation_ids=('job_id','nunique'));audit.to_csv(out/'invalidity.csv')
 dump(out/'provenance.json',dict(raw_sources=raw_sources,local_inputs=[dict(path=str(p.relative_to(ROOT)),sha256=sha(p)) for p in [ROOT/'configs/phase4_frozen_v1.json',DATA/'exp19/formal700_metadata.json',DATA/'exp19/formal700_jobs.jsonl',DATA/'exp19/formal700_manifest.json',DATA/'exp19/input_audit.json'] if p.exists()],denominators='Evaluation rows can reuse identical generation IDs. Bootstrap averages fixed AO backgrounds and menu permutations within step; NaN diagnostic events use available valid pairs only. Unique generations and evaluation attempts are distinct.'))
 dump(out/'metrics.json',dict(status='completed',evaluation_rows=len(frame),models=cfg['models'],steps_per_model=700,tasks_per_model=frame.task_id.nunique(),invalid_outputs=int((~frame.valid).sum()),raw_sources=raw_sources,estimand='Identity marginal effect mean two fixed AO backgrounds andtwo permutations withinstep;taskclusterbootstrap. Enrichedpanelnotnaturaloverallpopulation.',top10='Unobserved ranks stayunknown;MRR@KnotfullMRR',alternatives='Notadjudicated,nofeasibilityortasksuccessclaim',primary_family=8))
 (out/'execution.log').open('a').write('Completed actual two-model frozen Dynamic panel; no inference or label-informed inputs during analysis.\n');print(primary[['model','metric','effect','ci_low','ci_high']].to_string(index=False));return out
if __name__=='__main__':print(run())
