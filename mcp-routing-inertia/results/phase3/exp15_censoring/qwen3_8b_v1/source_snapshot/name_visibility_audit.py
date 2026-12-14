"""Audit name controls for residual clues, record sets and document truncation."""
import json
import numpy as np
import pandas as pd
from .common import ROOT,CFG,load,dump,estimate
from ..phase2.history import Tokens

def run(cfg):
    tok=Tokens();out=ROOT/'results/phase3/exp14/main_v1';rows=[]
    for line in (out/'menus.jsonl').read_text(encoding='utf8').splitlines():
        r=json.loads(line)
        for tool,text in zip(r['ids'],r['texts']):
            n=tok.n(text,True);rows.append(dict(task_id=r['task_id'],representation=r['representation'],mode=r['mode'],mapping_seed=r['mapping_seed'],tool_id=tool,document_tokens=n,document_truncated=n>512,exact_native_tool_reference_in_document=tool in text))
    a=pd.DataFrame(rows);a.to_parquet(out/'document_visibility_audit.parquet',index=False)
    eligible=a[a['mode']=='explicit_fields'].groupby('task_id').document_truncated.any();ids=set(eligible[~eligible].index)
    f=pd.read_parquet(out/'per_sample_results.parquet');f=f[(f['mode']=='explicit_fields')&f.task_id.isin(ids)&(f.condition=='F111')&f.representation.str.startswith('N')];f=f.groupby(['task_id','step_id','router','representation','subgroup']).mean(numeric_only=True).reset_index();ci=[]
    for (router,rep,subgroup),g in f.groupby(['router','representation','subgroup']):
        for metric in ['delta_hit','delta_server_hit','spillover_difference']:ci.append(dict(router=router,representation=rep,subgroup=subgroup,metric=metric,**estimate(g,g[metric],cfg)))
    pd.DataFrame(ci).to_csv(out/'no_document_truncation_sensitivity.csv',index=False)
    audit=pd.read_parquet(out/'input_audit.parquet');e=audit[(audit['mode']=='explicit_fields')&audit.representation.str.startswith('N')];violations=[]
    for key,g in e.groupby(['task_id','step_id','mapping_seed']):
        records={json.dumps(list(x)) for x in g.visible_native_records};states=set(g.state_sha)
        if len(records)!=1 or len(states)!=1:violations.append(str(key))
    dump(out/'name_visibility_checks.json',dict(tasks_with_all_seven_name_views_no_document_truncation=len(ids),total_panel_tasks=64,matched_identity_record_and_AO_violations=violations,document_rows=len(a),truncated_fraction=float(a.document_truncated.mean()),original_query_preserved='explicit_fields yes; audited_reference_replacement changes literal qualified-name references only',residual_server_measure='literal substring count, ambiguous generic/brand words may remain; not proof of complete anonymity',no_truncation_sensitivity='availability-based exploratory subgroup, not outcome-selected or a replacement primary cohort'))

if __name__=='__main__':run(load(CFG))
