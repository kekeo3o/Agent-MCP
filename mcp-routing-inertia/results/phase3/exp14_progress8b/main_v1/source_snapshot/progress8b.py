"""Actual candidate-blind 8B progress sensitivity on a fixed inherited panel."""
import json
import numpy as np
import pandas as pd
from .common import ROOT,load,dump,start,inputs,catalog,estimate,finish
from .exp14 import metrics
from .llm_jobs import h,write_jobs
from ..phase2.history import Tokens,components,render
from ..phase2.engine import CachedDense
from ..phase2.llm import compact_ids,menu_for,prompt_payload
from ..retrieval import Library,tool_text,rrf,order,INSTRUCTION

def run():
    cfg=load(ROOT/'configs/phase3_progress8b.json');out=start('exp14_progress8b','main_v1',cfg);tasks,schemas,samples=inputs();mapping=catalog()[1]
    source=ROOT/'results/phase3/exp15/qwen3_8b/progress_extraction30_v1';assert load(source/'completion.json')['status']=='completed'
    extracts={x['job_id']:x for x in map(json.loads,(source/'outputs.jsonl').read_text(encoding='utf8').splitlines())};metadata=load(ROOT/'data/processed/phase3/llm/progress_extraction30_local_metadata.json')
    tok=Tokens();dense=CachedDense(cfg);rows=[];audits=[];jobs=[];local=[]
    llm_cfg=load(ROOT/'configs/phase2_llm_formal.json');menu_tok=Tokens(ROOT/'.cache/phase2/qwen_tokenizer.json')
    for meta in metadata:
        tid,step=meta['task_id'],meta['step_id'];task=tasks[tid];sample=samples[(tid,step)];extraction=extracts[meta['job_id']];text=extraction['raw_output'] if not extraction.get('error') else ''
        full,_=components(task['batches'][:step],cfg['budgets'],tok);recent,_=components(task['batches'][step-1:step],cfg['budgets'],tok)
        views={'P0':task['user_query'],'P1':render(task['user_query'],full,'F011'),'P2':render(task['user_query'],recent,'F011'),
            'P3_8b_progress':task['user_query']+'\nVisible-prefix progress (model generated, unverified):\n'+tok.clip(text,cfg['state_tokens'])}
        ids=sorted(task['enabled_tools']);library=Library(ids,[tool_text(schemas[name]) for name in ids],dense,cfg)
        plans=[(view,identity,query+('\nPast tool identity:\n'+(recent['I'] if view=='P2' else full['I']) if identity else '')) for view,query in views.items() for identity in [False,True]]
        vectors=dense.query([query for _,_,query in plans]);bases={}
        for (view,identity,query),vector in zip(plans,vectors):
            assert tok.n(INSTRUCTION+query,True)<=512
            bm,bge=library.score(query,vector);rankings={router:[ids[i] for i in order(score)] for router,score in dict(bm25=bm,bge=bge,hybrid=rrf([bm,bge],cfg['rrf_k'])).items()}
            if not identity:bases[view]=rankings
            for router,rank in rankings.items():rows.append(dict(task_id=tid,step_id=step,router=router,condition=view,identity=identity,subgroup=sample['switch_subgroup'],ranking=rank,**metrics(rank,bases[view][router],sample,task,mapping)))
            audits.append(dict(task_id=tid,step_id=step,condition=view,identity=identity,actual_input=query,input_tokens=tok.n(INSTRUCTION+query,True),source_job_id=meta['job_id'],extraction_finish=extraction['finish_reason'],extraction_error=extraction.get('error'),full_native_name_mentions=sum(name in text for name in ids)))
        for seed in cfg['menu_seeds']:
            opaque=compact_ids(ids,23,tid);menu,_=menu_for(task,schemas,opaque,seed,menu_tok,llm_cfg)
            for view,identity,query in plans:
                if view not in ['P0','P3_8b_progress']:continue
                # The SAME actual task/progress/identity text as retrieval diagnostic, not future labels.
                payload=prompt_payload(query,'',menu,llm_cfg);k=min(10,len(ids));messages=payload['messages'];messages[0]['content']=messages[0]['content'].replace('exactly five distinct IDs',f'exactly {k} distinct IDs')
                job=dict(messages=messages,allowed_ids=sorted(opaque.values()),output_k=k,grammar=True,max_new_tokens=256);job['job_id']=h(job);jobs.append(job)
                local.append(dict(job_id=job['job_id'],task_id=tid,step_id=step,condition=view+('_identity' if identity else '_no_identity'),menu_seed=seed,subgroup=sample['switch_subgroup'],candidate_mapping=opaque,reference_tools=sample['reference_next_tool_set'],previous_tools=sample['previous_tools'],seen_tools=sample['unique_previous_tools']))
    dense.save();frame=pd.DataFrame(rows);pd.DataFrame(audits).to_parquet(out/'input_audit.parquet',index=False);ci=[];summary=[]
    for (router,view,identity,group),g in frame.groupby(['router','condition','identity','subgroup']):
        fields=dict(router=router,condition=view,identity=identity,subgroup=group);metrics_=['base_hit','history_hit','delta_hit','delta_server_hit','server_exclusion','spillover_difference']
        summary.append(dict(**fields,n=len(g),n_tasks=g.task_id.nunique(),**g[metrics_].mean().to_dict()))
        if identity:
            for metric in metrics_:ci.append(dict(**fields,metric=metric,**estimate(g,g[metric],cfg)))
    folder=ROOT/'data/processed/phase3/progress8b';folder.mkdir(parents=True,exist_ok=True);write_jobs(folder/'stage30_top10.jsonl',jobs);dump(folder/'local_evaluation_metadata.json',local)
    finish(out,frame,pd.DataFrame(summary),pd.DataFrame(ci),dict(status='completed',tasks=len(metadata),llm_jobs=len(jobs),extractions_regenerated=True,
        semantics='8B plain progress is unverified model output,not human stage gold. Keep truncation/error/identity mentions. P4 not executed.',
        stage_rule='Fixed30panel chosen before8Boutputs;P3vsP0are information-view diagnostics,not semantic-equivalent interventions'))
    return out
if __name__=='__main__':print(run())
