"""Audit completed development trials, preserving raw failures and unknown causes."""
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .common import ROOT,REPORT,RESULT,load,dump,start,sha
from .exp21_audit import analyze_trial,TAGS
from ..phase2.core import bootstrap

def run(name='native8b_budget_v1',pattern='qwen8b_dev_stage*_worker*_v1'):
 cfg=load(ROOT/'configs/phase4_frozen_v1.json');out=start('exp21_analysis',name,cfg);rows=[];events=[];raw=out/'raw_outputs.jsonl';sources=[]
 for run in sorted((RESULT/'exp21_baseline').glob(pattern)):
  config=load(run/'run_config.json');assert load(run/'completion.json')['status']=='completed'
  for folder in sorted((run/'trials').iterdir()):
   if not (folder/'result.json').exists():continue
   r,evidence,details=analyze_trial(folder,'qwen8b_native_public10_v3');actual=load(folder/'result.json');r.update(actual);r.update(run=run.name,budget_stage=config['config'].get('name','regression_full_observations'),protocol='phase4_native8b_budget',raw_trial=str(folder.relative_to(ROOT)),final_file_hashes_available=(folder/'final_file_hashes.json').exists(),final_sandbox_available=(folder/'sandbox').exists());r['missing_files_json']=json.dumps([p for p in json.loads(r['missing_files_json']) if p!='final_state_manifest.json'])
   models=[json.loads(l) for l in (folder/'model_outputs.jsonl').read_text(encoding='utf8').splitlines()];r['last_output_finish_reason']=models[-1].get('raw_response',{}).get('choices',[{}])[0].get('finish_reason') if models else None
   rows.append(r);events.extend(dict(run=run.name,task_id=r['task_id'],trial_id=r['trial_id'],**ev) for ev in evidence);sources.append(dict(path=str((folder/'result.json').relative_to(ROOT)),sha256=sha(folder/'result.json')))
   with raw.open('a',encoding='utf8') as dst:
    for m in models:dst.write(json.dumps(dict(run=run.name,task_id=r['task_id'],**m),ensure_ascii=True)+'\n')
 f=pd.DataFrame(rows);assert not f.duplicated(['task_id','budget_stage']).any();f.to_parquet(out/'per_sample_results.parquet',index=False);pd.DataFrame(events).to_parquet(out/'evidence_events.parquet',index=False);summaries=[];cis=[]
 metrics=['official_task_success','protocol_error','tool_schema_path_error','repetition_pattern','budget_pressure','length_outputs','context_drop_turns','tool_calls','failed_tool_calls','repeated_exact_calls','invalid_model_actions','blocked_outside_sandbox_paths','latency_seconds','prompt_tokens','completion_tokens']
 for stage,g in f.groupby('budget_stage'):
  summary=dict(stage=stage,trials=len(g),tasks=g.task_id.nunique(),**g[metrics].mean().to_dict(),latency_median=g.latency_seconds.median(),latency_p90=g.latency_seconds.quantile(.9),latency_p95=g.latency_seconds.quantile(.95));summaries.append(summary)
  for metric in ['official_task_success','length_outputs','repeated_exact_calls']:cis.append(dict(stage=stage,metric=metric,**bootstrap(g[metric],g.task_id,cfg['bootstrap_repeats'],cfg['seed'])))
 summary=pd.DataFrame(summaries);summary.to_csv(out/'summary.csv',index=False);pd.DataFrame(cis).to_csv(out/'bootstrap_ci.csv',index=False);f.pivot(index='task_id',columns='budget_stage',values='official_task_success').to_csv(out/'task_success_matrix.csv')
 dump(out/'metrics.json',dict(status='completed',trials=len(f),independent_tasks=f.task_id.nunique(),successes=int(f.official_task_success.sum()),development_only=True,gate=.6,gate_passed=bool(summary.official_task_success.max()>=.6),wire_mismatches=int((f.wire_call_requests!=f.tool_calls).sum()),final_states_available=int(f.final_sandbox_available.sum()),caution='Zero observed successes gives a degenerate ordinary bootstrap CI; this does NOT establish a zero population success probability. n10 Wilson95 upper~.278. Budget variants not independent tasks.',sources=sources))
 plots=ROOT/'plots/phase4';plots.mkdir(parents=True,exist_ok=True);fig,axes=plt.subplots(1,3,figsize=(10,3.2));labels=summary.stage.tolist();x=np.arange(len(labels))
 for ax,metric,title in zip(axes,['official_task_success','length_outputs','repeated_exact_calls'],['Official success (development)','Length-limit outputs / trial','Repeated exact calls / trial']):
  ax.bar(x,summary[metric],color='#4477aa');ax.set_xticks(x,[s.replace('_','\n') for s in labels],fontsize=7);ax.set_title(title,fontsize=9);ax.spines[['top','right']].set_visible(False)
 axes[0].axhline(.6,color='#cc6677',ls='--',label='Engineering gate');axes[0].set_ylim(0,1);axes[0].legend(fontsize=7);fig.tight_layout()
 for ext in ['png','pdf']:fig.savefig(plots/f'exp21_{name}.{ext}',dpi=250)
 plt.close(fig);(out/'execution.log').open('a').write('Analyzed actual development runs only; holdout untouched.\n');print(out);return out
if __name__=='__main__':run()
