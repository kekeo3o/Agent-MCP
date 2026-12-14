"""Recompute supplied claims and case labels from original raw rankings."""
import json
import pandas as pd
from .common import ROOT,REPORT,load,dump,CFG,inputs,catalog,context,estimate
from ..phase2.identity_pairs import PAIRS
from ..phase2.llm import G

def run(cfg):
    tasks,schemas,samples=inputs(); _,mapping,_=catalog(); rows=[]
    f=pd.read_parquet(ROOT/'results/phase2/exp7/main_v1/per_sample_results.parquet');f=f[f.representation=='R1']
    llm=pd.read_parquet(ROOT/'results/phase2/exp10/formal_v1/per_sample_results.parquet');llm['condition']=llm.condition.map(G);llm['router']='qwen3_1.7b_q8'
    for data in [f,llm]:
        for router,g in data.groupby('router'):
            p=g.groupby(['task_id','step_id','switch_subgroup','condition'])[['hit@1','hit@5']].mean().unstack('condition')
            for metric in ['hit@1','hit@5']:
                delta=sum(p[(metric,h)]-p[(metric,b)] for b,h in PAIRS)/4
                for subgroup in sorted(set(p.index.get_level_values(2))):
                    selected=delta.index.get_level_values(2)==subgroup;v=delta[selected]
                    rows.append(dict(router=router,subgroup=subgroup,metric=metric,**estimate(pd.DataFrame({'task_id':v.index.get_level_values(0)}),v.to_numpy(),cfg)))
    pd.DataFrame(rows).to_csv(REPORT/'phase2_statistics_recomputed.csv',index=False)
    cases=[]
    for n in [35,52]:
        c=load(ROOT/f'reports/phase2/cases/case_{n:03d}.json');s=samples[(c['task_id'],c['step_id'])];ctx=context(s,tasks[s['task_id']],mapping)
        table=[]
        for r in c['retrieval_results']:
            table.append({k:r[k] for k in ['router','representation','condition','previous_rank','reference_rank','inertia_rank','inertia_exit@5']})
        ll=[]
        for r in c['llm_results']:
            ll.append({k:r[k] for k in ['condition','menu_seed','valid','reference_rank_top5','previous_rank_top5','hit@5']})
        # Explicitly distinguish original NoHistory-vs-full event category from four identity pairs.
        bm={r['condition']:r for r in c['retrieval_results'] if r['router']=='bm25' and r['representation']=='R1'}
        bm_event=bool(bm['F111']['previous_rank']<bm['F000']['previous_rank'] and bm['F111']['reference_rank']>bm['F000']['reference_rank'])
        lm={}
        for r in c['llm_results']:lm[(r['menu_seed'],r['condition'])]=r
        events=[]
        for seed in [0,1]:
            b=lm.get((seed,'G0'));h=lm.get((seed,'G5'))
            if b and h:
                from ..phase2.identity_pairs import rank_movement
                op=rank_movement(b['previous_rank_top5'],h['previous_rank_top5'],True);nd=rank_movement(b['reference_rank_top5'],h['reference_rank_top5'],False)
                events.append(dict(seed=seed,valid_pair=bool(b['valid'] and h['valid']),observed_event=bool(b['valid'] and h['valid'] and op is True and nd is True)))
        cases.append(dict(case=n,task_id=c['task_id'],step_id=c['step_id'],original_categories=c['selection_categories'],verified_subgroup=ctx['group'],
            previous_tools=s['previous_tools'],reference_tools=s['reference_next_tool_set'],bm25_full_vs_none_event=bm_event,llm_full_vs_none_events=events,retrieval_table=table,llm_table=ll,
            caution='Case selection label is not a cross-server label; no real execution or alternative-path verification'))
    dump(REPORT/'case35_case52_audit.json',cases)

if __name__=='__main__':run(load(CFG))
