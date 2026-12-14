"""Analyze the fixed small generative transfer controls, preserving seed clustering."""
import numpy as np
import pandas as pd
from ..common import ROOT,load,dump
from .core import P2,REPORT,bootstrap

def completed_control(mode):
    return next(P2/'exp10'/(mode+'_'+v) for v in ['v2','v1'] if (P2/'exp10'/(mode+'_'+v)/'metrics.json').exists())

def run(cfg):
    rep=completed_control('repetition'); ids=completed_control('identity'); r=pd.read_parquet(rep/'per_sample_results.parquet'); idf=pd.read_parquet(ids/'per_sample_results.parquet'); records=[]; base=r[r.condition=='C_old_0'].set_index(['task_id','step_id'])
    for row in r.to_dict('records'):
        target=row.get('intervention_identity'); row['intervention_exposure5']=float(target in row['ranking']) if isinstance(target,str) else np.nan
        b=base.loc[(row['task_id'],row['step_id'])]; row['intervention_exposure5_gain']=row['intervention_exposure5']-float(target in b.ranking) if isinstance(target,str) else np.nan
        row['intervention_is_reference']=target in row['reference_next_tool_set'] if isinstance(target,str) else None; records.append(row)
    r=pd.DataFrame(records); r.to_parquet(rep/'intervention_candidate_diagnostics.parquet',index=False); summaries=[]
    for (control,n,trunc),g in r.groupby(['control','repetition','identity_truncated']):
        for metric in ['hit@1','hit@5','previous_exposure@5','intervention_exposure5','intervention_exposure5_gain']:
            summaries.append(dict(control=control,repetition=n,identity_truncated=trunc,metric=metric,**bootstrap(g[metric],g.task_id,cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(summaries).to_csv(rep/'transfer_bootstrap.csv',index=False)
    # Mapping seeds are averaged inside each task-step before bootstrap.
    metrics=['hit@1','hit@5','mrr_at5','previous_exposure@5','valid']; averaged=idf.groupby(['task_id','step_id','group','variant','control'])[metrics].mean().reset_index(); id_effects=[]
    for (variant,group),g in averaged.groupby(['variant','group']):
        for metric in metrics:
            p=g.pivot(index=['task_id','step_id'],columns='control',values=metric)
            for control in ['previous','unrelated']:
                delta=p[control]-p['none']; id_effects.append(dict(variant=variant,subgroup=group,control=control,metric=metric,**bootstrap(delta,delta.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(id_effects).to_csv(ids/'mapping_seed_averaged_effects.csv',index=False)
    # Confirm the explicit null-handling recovery did not regenerate/repair old outputs.
    old=P2/'exp10/repetition_v1/rows.jsonl'; recovery=None
    if old.exists() and rep.name=='repetition_v2':
        v1=pd.read_json(old,lines=True); paired=v1[['task_id','step_id','condition','cache_key','raw_output']].merge(r[['task_id','step_id','condition','cache_key','raw_output','cache_hit']],on=['task_id','step_id','condition'],suffixes=('_old','_new'))
        recovery=dict(partial_old_rows=len(v1),paired_rows=len(paired),same_payload_cache_keys=int((paired.cache_key_old==paired.cache_key_new).sum()),identical_first_outputs=int((paired.raw_output_old==paired.raw_output_new).sum()),reused_cached_rows=int(paired.cache_hit.sum()),new_run_total_cache_hits=int(r.cache_hit.sum()),new_run_fresh_requests=int((~r.cache_hit.astype(bool)).sum())); assert recovery['same_payload_cache_keys']==len(v1) and recovery['identical_first_outputs']==len(v1)
        dump(rep/'recovery_validation.json',recovery)
    sensitivity=pd.read_parquet(P2/'exp10/budget_sensitivity_v1/per_sample_results.parquet'); spans=sensitivity.groupby(['task_id','step_id','representation']).prompt_tokens_actual.agg(['min','max']).reset_index(); spans['prompt_token_span']=spans['max']-spans['min']; spans.to_csv(REPORT/'audits/llm_length_matched_actual_token_spans.csv',index=False)
    from .reporting import table,effect_table
    report='# 生成式重复与匿名ID迁移对照\n\n所有任务按固定hash从正式面板选取，未按命中/惯性事件筛选。重复仅指同一个身份标签的文本重复，不是额外执行。固定A/O；两次模型输入相同的n=0对照不作独立证据。这里是小面板内部探索，不是跨模型普遍性验证。\n\n## 8个Switch的重复\n\n'+table(pd.DataFrame(summaries)[lambda x:(x.repetition==10)&x.metric.isin(['hit@5','previous_exposure@5','intervention_exposure5_gain'])],['control','identity_truncated','metric','effect','ci_low','ci_high','n'])+'\n\n这8例的全部条件Hit@1均为0，存在明显地板效应，不能据此推断身份不会造成额外损害；也不能用128条件记录当128个独立样本。旧工具Top5暴露可增加，但参考Hit@5没有稳定单调损害模式。低词汇重合候选本身的暴露另算，不以旧工具暴露变化替代它。“unrelated”只是控制代码名，不是经过人工确认的功能无关标签。未截断与截断分开输出，置信区间很宽。\n\n## 匿名ID：3Repeat/3Switch、3映射种子\n\n'+effect_table(pd.DataFrame(id_effects)[lambda x:x.metric.isin(['hit@1','hit@5'])])+'\n\n每步骤先平均三个映射种子，每组只有3个独立任务。隐藏原名与保留原名的绝对分数不能直接归因身份偏差；应分别比较同一菜单版本的previous/none/unrelated。名称在描述/A/O残留有计数，随机ID仍会字符串匹配。当前小样本不支持强结论，也不应把某个孤立大差值称新机制。\n\n## 恢复与长度控制\n\n'+json_text(recovery)+'\n\n原repetition_v1在可空描述处中断，112条首输出保留。新v2不修改其prompt或输出，相同payload复用缓存；真实null保持无描述，不编写替代说明。\n\n'+table(spans.groupby('representation').prompt_token_span.agg(['median','max']).reset_index())+'\n\n长度填充匹配字段token数，不保证序列化后的整个模型prompt严格等长；JSON转义与token边界仍有差异，以上为实际输入范围，不能把它叫纯长度因果试验。该20任务子集用于敏感性，而非新的独立确认。\n'
    (REPORT/'TRANSFER_CONTROL_REPORT.md').write_text(report,encoding='utf-8'); return recovery

def json_text(value):
    import json
    return '```json\n'+json.dumps(value,ensure_ascii=False,indent=2)+'\n```'

if __name__=='__main__': print(run(load(ROOT/'configs/phase2_full.json')))
