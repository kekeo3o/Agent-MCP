"""Small fixed-panel identity and progress diagnostics; not stage gold truth."""
import argparse
import numpy as np
import pandas as pd
from .common import ROOT,CFG,load,dump,start,estimate,finish
from .generative_analysis import evaluate

def mechanism():
    cfg=load(CFG);out=start('exp15_mechanism','qwen3_8b_v1',cfg)
    conditions=['G4_server_only','G5_tool_only','G6_anonymous']
    frame=evaluate('qwen3_8b','mechanism20_v1','local_evaluation_metadata.json',conditions=conditions)
    original=pd.read_parquet(ROOT/'results/phase3/exp15/qwen3_8b/common300_v1/per_sample_results.parquet')
    bases=original[original.menu_seed==0].set_index(['task_id','step_id','condition']);rows=[]
    for _,row in frame.iterrows():
        base=bases.loc[(row.task_id,row.step_id,'G2_arguments_observations')]
        full=bases.loc[(row.task_id,row.step_id,'G3_full_history')]
        record=dict(task_id=row.task_id,step_id=row.step_id,condition=row.condition,subgroup=row.subgroup,valid=row.valid,
            prompt_tokens=row.prompt_tokens)
        for k in [1,3,5,10]:
            for metric in ['hit','server_hit','old_share']:
                key=f'{metric}@{k}'
                record['base_'+key]=base[key];record['history_'+key]=row[key];record['delta_'+key]=row[key]-base[key]
                record['minus_full_identity_'+key]=row[key]-full[key]
        rows.append(record)
    paired=pd.DataFrame(rows);ci=[]
    for (condition,group),g in paired.groupby(['condition','subgroup']):
        for metric in [x for x in paired if x.startswith(('delta_','minus_full_identity_'))]:ci.append(dict(condition=condition,subgroup=group,metric=metric,**estimate(g,g[metric],cfg)))
    summary=paired.groupby(['condition','subgroup']).mean(numeric_only=True).reset_index()
    finish(out,paired,summary,pd.DataFrame(ci),dict(status='completed',tasks=paired.task_id.nunique(),steps=paired[['task_id','step_id']].drop_duplicates().shape[0],
        scope='20fixedtasks;AOheldfixed;server-only/tool-only/anonymous-explicitfields;residualbrandandsemanticcluesremain;largeexploratoryCI.No equal-information claim.'))

def stage():
    cfg=load(CFG);out=start('exp15_progress','qwen3_8b_v1',cfg)
    conditions=['P0_no_identity','P0_identity','P3_8b_progress_no_identity','P3_8b_progress_identity']
    frame=evaluate('qwen3_8b','stage30_v1/merged',ROOT/'data/processed/phase3/progress8b/local_evaluation_metadata_v2.json',conditions=conditions)
    by={key:group.set_index(['task_id','step_id','menu_seed']) for key,group in frame.groupby('condition')};rows=[]
    for index,base in by['P0_no_identity'].iterrows():
        identity=by['P0_identity'].loc[index];state=by['P3_8b_progress_no_identity'].loc[index];state_identity=by['P3_8b_progress_identity'].loc[index]
        row=dict(task_id=index[0],step_id=index[1],menu_seed=index[2],subgroup=base.subgroup)
        for k in [1,3,5,10]:
            key=f'hit@{k}';row.update({f'p0_base_hit@{k}':base[key],f'p0_identity_effect@{k}':identity[key]-base[key],f'p3_base_hit@{k}':state[key],f'p3_identity_effect@{k}':state_identity[key]-state[key],
                f'progress_no_identity_gain@{k}':state[key]-base[key],f'identity_effect_difference_after_progress@{k}':(state_identity[key]-state[key])-(identity[key]-base[key])})
        rows.append(row)
    avg=pd.DataFrame(rows).groupby(['task_id','step_id','subgroup']).mean(numeric_only=True).reset_index();ci=[]
    for group,g in avg.groupby('subgroup'):
        for metric in [x for x in avg if '@' in x]:ci.append(dict(subgroup=group,metric=metric,**estimate(g,g[metric],cfg)))
    finish(out,avg,avg.groupby('subgroup').mean(numeric_only=True).reset_index(),pd.DataFrame(ci),dict(status='completed',tasks=avg.task_id.nunique(),
        scope='Fixedinherited30tasks;10cross.8Bprogressgeneratedfromvisibleprefixwithoutcandidatemenu;notverifiedstagegold.P4notperformed.Nofuturelabelsusedininference.',
        limitations='Progress summary may be incomplete or incorrect. State/no-state information differs intentionally. Wide intervals cannot establish that stages explain most server effects.'))
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--kind',choices=['mechanism','stage'],required=True);args=parser.parse_args();mechanism() if args.kind=='mechanism' else stage()
