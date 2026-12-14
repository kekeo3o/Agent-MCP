"""Actual native Agent outcomes; count plot avoids interpreting zero bootstrap intervals as certainty."""
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from routing_inertia.phase3.common import ROOT,REPORT,dump

def run():
    name='qwen8b_native_public10_v3';folder=ROOT/'results/phase3/exp17_analysis'/f'{name}_parallel';source=ROOT/'results/phase3/exp17'/name
    frame=pd.read_parquet(folder/'per_sample_results.parquet');summary=pd.read_csv(folder/'summary.csv').set_index('condition');conditions=['all_tools','no_history','full_history','identity','recent_history'];labels=['All tools\nK=14','No history\nK=5','Full history\nK=5','Identity\nK=5','Recent\nK=5']
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42})
    fig,axs=plt.subplots(1,2,figsize=(10,3.7));x=np.arange(5);success=frame.groupby('condition').official_task_success.sum().reindex(conditions)
    axs[0].bar(x,success,color=['#999999']+['#4477AA']*4);axs[0].set_ylim(0,10);axs[0].set_ylabel('Officially verified successes / 10 tasks')
    for i,value in enumerate(success):axs[0].text(i,value+.15,str(int(value)),ha='center')
    axs[1].bar(x,summary.loc[conditions,'tool_calls'],color=['#999999']+['#4477AA']*4);axs[1].set_ylabel('Mean actual MCP calls / trial')
    for ax in axs:ax.set_xticks(x,labels,fontsize=8)
    fig.suptitle('Native Qwen3-8B public single-server pilot; AllTools has a larger menu\nEvery condition also has one controller retrieval function; descriptive only',fontsize=10);fig.tight_layout()
    for ext in ['png','pdf']:fig.savefig(ROOT/'plots/phase3'/('exp17_native_public_outcomes.'+ext),dpi=260,bbox_inches='tight')
    plt.close(fig)
    matrix=frame.pivot(index='task_id',columns='condition',values='official_task_success').reindex(columns=conditions);matrix.to_csv(folder/'task_success_matrix.csv')
    audit=[]
    for _,row in frame.iterrows():
        trial=source/'trials'/row.trial_id;records=[json.loads(line) for line in (trial/'model_outputs.jsonl').read_text(encoding='utf8').splitlines()];tokens=[r['input_token_count'] for r in records];clipped=sum('[observation clipped]' in json.dumps(r['payload']) for r in records)
        audit.append(dict(task_id=row.task_id,condition=row.condition,trial_id=row.trial_id,official_success=bool(row.official_task_success),raw_trial=str(trial.relative_to(ROOT)),generations=len(records),length_terminated_outputs=sum(r.get('raw_response',{}).get('choices',[{}])[0].get('finish_reason')=='length' for r in records),max_input_tokens=max(tokens,default=0),turns_with_clipped_observations=clipped,context_groups_dropped_turns=sum(r.get('retained_interactions',0)<r.get('history_interactions',0) for r in records)))
    pd.DataFrame(audit).to_csv(folder/'observation_context_audit.csv',index=False)
    latency=[]
    for condition,g in frame.groupby('condition'):
        latency.append(dict(condition=condition,n=len(g),median_seconds=g.latency_seconds.median(),p90_seconds=g.latency_seconds.quantile(.9),max_seconds=g.latency_seconds.max(),sum_seconds=g.latency_seconds.sum(),median_generations=g.model_generations.median()))
    pd.DataFrame(latency).to_csv(folder/'latency_distribution.csv',index=False)
    selected=frame.sort_values(['official_task_success','task_id','condition'],ascending=[False,True,True]).head(5)
    cases=[]
    for _,row in selected.iterrows():
        path=source/'trials'/row.trial_id;cases.append(dict(task_id=row.task_id,condition=row.condition,result=json.loads((path/'result.json').read_text()),verifier_stdout=(path/'verifier_stdout.log').read_text(encoding='utf8'),full_schema_path=str((path/'full_tool_schemas.json').relative_to(ROOT)),model_raw_path=str((path/'model_outputs.jsonl').relative_to(ROOT)),mcp_wire_path=str((path/'mcp_wire.jsonl').relative_to(ROOT)),causal_claim=False))
    dump(REPORT/'native_agent_verified_cases.json',dict(selection='Successful trials first then task/condition order; descriptive case review, not prevalence estimation',cases=cases))
if __name__=='__main__':run()
