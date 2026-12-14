"""Frozen independent-dataset protocol; evaluate only actual completed outputs."""
import numpy as np
import pandas as pd
from .common import ROOT,CFG,load,dump,holm
from .generative_analysis import evaluate,analyze_frames
def run():
    meta=ROOT/'data/processed/phase3/dynamic_llm/local_evaluation_metadata.json';rows=load(meta);mapping={}
    for row in rows:
        for tool,server in row['server_mapping'].items():
            assert tool not in mapping or mapping[tool]==server
            mapping[tool]=server
    frame=evaluate('qwen3_8b','dynamic100_v1/merged',meta,experiment='exp16',mapping_override=mapping)
    avg,ci=analyze_frames('qwen3_8b',[frame],load(CFG),'dynamic100_analysis',experiment='exp16',mapping_override=mapping)
    out=ROOT/'results/phase3/exp16/qwen3_8b/dynamic100_analysis';within=pd.read_csv(out/'within_task_effect.csv')
    primary=ci[(ci.subgroup=='switch_across_servers')&ci.metric.isin(['delta_hit@5','delta_server_hit@5','unused_old_new_count@5','server_exit@5_observed'])].copy()
    primary=pd.concat([primary,within],ignore_index=True);primary['family']='independent_dynamic_qwen_5';primary['adjustment_p']=primary.p_value.fillna(1)
    tmp=primary.copy();tmp['p_value']=tmp.adjustment_p;primary['p_holm']=holm(tmp).p_holm.where(primary.p_value.notna());primary.to_csv(out/'primary_holm.csv',index=False)
    dump(out/'independent_scope.json',dict(dataset='DynamicMCPBench',revision=load(ROOT/'data/metadata/phase3/external/TokenWasteGroup__DynamicMCPBench/info.json')['sha'],
        panel=load(ROOT/'data/processed/phase3/dynamic_llm/panel_manifest.json'),family_size=5,
        limitation='40crosssteps40tasks;100-taskpilotone-step/task,sointra-taskcross-minus-samenotestimable.Thisisreportedmissing,notzero.Naturallygeneratedreferencealternativesnotjudged.',
        raw_source='Released recorded-world benchmark, not a live external Agent trial'))
    return out
if __name__=='__main__':print(run())
