"""Task-clustered analysis of actual public-task MCP trials, not mock policy."""
import argparse
import json
import logging
import numpy as np
import pandas as pd
from .common import ROOT,CFG,load,estimate,start,finish,dump

def run(name):
    source=ROOT/'results/phase3/exp17'/name
    complete=load(source/'completion.json');assert complete['status'].startswith('completed')
    records=load(source/'per_sample_results.json');cfg=load(CFG)
    out=start('exp17_analysis',name,cfg);frame=pd.DataFrame(records)
    expected=complete['planned_trials'];metrics=['official_task_success','tool_calls','failed_tool_calls','repeated_exact_calls',
        'invalid_model_actions','reretrievals','max_step_termination','latency_seconds','prompt_tokens','completion_tokens']
    summary=[];intervals=[]
    for condition,group in frame.groupby('condition'):
        summary.append(dict(condition=condition,n_tasks=group.task_id.nunique(),n_trials=len(group),**group[metrics].mean().to_dict()))
        for metric in metrics:intervals.append(dict(condition=condition,contrast='absolute',metric=metric,**estimate(group,group[metric],cfg)))
    base=frame[frame.condition=='no_history'].set_index('task_id')
    for condition in ['full_history','identity','recent_history']:
        history=frame[frame.condition==condition].set_index('task_id');ids=base.index.intersection(history.index)
        paired=base.loc[ids].reset_index()
        for metric in metrics:
            difference=history.loc[ids,metric].to_numpy(dtype=float)-base.loc[ids,metric].to_numpy(dtype=float)
            intervals.append(dict(condition=condition,contrast='minus_no_history_same_budget',metric=metric,**estimate(paired,difference,cfg)))
    # Check restored file CONTENTS, not different absolute sandbox directory paths.
    initial=frame.groupby('task_id').initial_state_hash.nunique()
    assert (initial==1).all(),'Matched conditions do not share initial state'
    events=[]
    for path in source.glob('trials/*/router.jsonl'):
        for line in path.read_text(encoding='utf8').splitlines():
            row=json.loads(line);events.append(dict(trial_id=path.parent.name,turn=row['turn'],
                candidate_server_count=len(set(row['servers'])),effective_k=row['effective_k']))
    pd.DataFrame(events).to_parquet(out/'candidate_coverage.parquet',index=False)
    error_trials=[json.loads(line) for line in (source/'execution.log').read_text(encoding='utf8').splitlines() if 'infrastructure_error' in json.loads(line)]
    dump(out/'infrastructure_errors.json',error_trials)
    result=dict(status='completed',actual_trials=len(frame),planned_trials=expected,n_tasks=frame.task_id.nunique(),
        infrastructure_errors=len(error_trials),official_successes=int(frame.official_task_success.sum()),
        scope='Real public MCPMark filesystem tasks; single-server, not independent cross-server confirmation or security evidence',
        inference='Actual executor, actual MCP request/results, official verifier. Baseline1.7B or8B identity is preserved in source run config.',
        repeated_calls='Exact repetition only; necessity not verified. verified_unnecessary_calls remains null.',
        floor_warning='An all-zero success pilot has no ability to diagnose differential routing impact. Degenerate bootstrap intervals do not establish equivalence or general zero success probability.',
        comparisons='Exploratory task-paired contrasts; AllTools has larger menu and is only a diagnostic execution baseline; latency descriptive.',
        initial_state_consistent=True,source_config=load(source/'run_config.json'))
    finish(out,frame,pd.DataFrame(summary),pd.DataFrame(intervals),result)
    return out
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--name',required=True);args=parser.parse_args();print(run(args.name))
