"""Post-run format diagnosis only; no output repair, inference or primary rescoring."""
import json,collections
import pandas as pd
from ..common import ROOT,load,dump
from .core import P2,REPORT
from .state import FIELDS,evidence_audit
from .audit import lines

def decoded_strings(value,depth=0):
    if depth>8: return []
    if isinstance(value,str):
        result=[value]
        try: parsed=json.loads(value)
        except (ValueError,TypeError): return result
        if parsed!=value: result.extend(decoded_strings(parsed,depth+1))
        return result
    if isinstance(value,dict): return [s for v in value.values() for s in decoded_strings(v,depth+1)]
    if isinstance(value,list): return [s for v in value for s in decoded_strings(v,depth+1)]
    return []

def run():
    out=P2/'exp11/state_v1'; tasks=load(ROOT/'data/processed/atlas_tasks.json'); rows=[]; quote_rows=[]
    for r in lines(out/'extractions.jsonl'):
        if r['kind']!='state': continue
        text=r['output'].strip(); normalized=text; fence=text.startswith('```') and text.endswith('```')
        if fence: normalized='\n'.join(text.splitlines()[1:-1])
        audit=evidence_audit(normalized,tasks[r['task_id']]['batches'][:r['step_id']]); response=r.get('raw_response') or {}; choices=response.get('choices') or []
        history=tasks[r['task_id']]['batches'][:r['step_id']]; visible=[]; section=None
        for line in r['source_visible_history'].splitlines():
            if line in ['Tool identity:','Past arguments:','Past observations:']: section=line
            if section!='Past observations:': continue
            try: item=json.loads(line)
            except ValueError: continue
            if isinstance(item,dict): visible.extend(decoded_strings(item.get('value')))
        for q in audit.get('quote_checks',[]):
            steps=[i for i in q['claimed_steps'] if isinstance(i,int) and 0<=i<len(history)]; observations=[c.get('observation') for i in (steps or range(len(history))) for c in history[i]['calls']]; originals=[s for o in observations for s in decoded_strings(o)]; norm=lambda x:' '.join(x.split())
            quote_rows.append(dict(task_id=r['task_id'],step_id=r['step_id'],quote=q['quote'],claimed_steps=q['claimed_steps'],exact_match_decoded_observation=any(q['quote'] in s for s in originals),whitespace_match_decoded_observation=any(norm(q['quote']) in norm(s) for s in originals),exact_match_decoded_visible_input=any(q['quote'] in s for s in visible),whitespace_match_decoded_visible_input=any(norm(q['quote']) in norm(s) for s in visible)))
        try: parsed=json.loads(text)
        except ValueError: parsed=None
        missing=[k for k in FIELDS if not isinstance(parsed,dict) or k not in parsed]; wrong=[k for k in FIELDS if isinstance(parsed,dict) and k in parsed and not isinstance(parsed[k],list)]
        rows.append(dict(task_id=r['task_id'],step_id=r['step_id'],strict_json=r['evidence_audit'].get('json_valid',False),strict_schema=r['evidence_audit'].get('schema_valid',False),complete_markdown_fence=fence,one_fence_normalized_json=audit['json_valid'],one_fence_normalized_schema=audit['schema_valid'],missing_keys=missing,wrong_array_types=wrong,only_missing_global_evidence_index=isinstance(parsed,dict) and missing==['evidence_step_ids'] and not wrong,finish_reason=choices[0].get('finish_reason') if choices else None,completion_tokens=response.get('usage',{}).get('completion_tokens')))
    pd.DataFrame(rows).to_csv(REPORT/'audits/state_format_diagnosis.csv',index=False)
    pd.DataFrame(quote_rows).to_csv(REPORT/'audits/state_decoded_quote_checks.csv',index=False)
    summary=dict(samples=len(rows),strict_json_valid=sum(r['strict_json'] for r in rows),strict_schema_valid=sum(r['strict_schema'] for r in rows),one_fence_normalized_json_valid=sum(r['one_fence_normalized_json'] for r in rows),one_fence_normalized_schema_valid=sum(r['one_fence_normalized_schema'] for r in rows),only_missing_global_evidence_index=sum(r['only_missing_global_evidence_index'] for r in rows),finish_reasons=dict(collections.Counter(r['finish_reason'] for r in rows)),scope='Diagnostic parse only. Strict predeclared pipeline scores unchanged; no JSON repair, missing-field insertion or model retry.')
    dump(REPORT/'audits/state_format_diagnosis.json',summary)
    text='# 状态格式失败的原因与解释边界\n\n'+json.dumps(summary,ensure_ascii=False,indent=2)+'\n\n严格7数组契约只通过2/30，不应笼统说成只有2个状态在语义上正确。17/30达到512-token输出上限；另有10个可解析JSON仅缺少顶层evidence_step_ids（部分事实仍带局部步号）。因此契约约束、输出长度与模型格式能力是主要工程瓶颈；它们不等于事实幻觉或任务状态理论无效。只去一层完整Markdown围栏也单列诊断，没有事后放宽主评价或重新推理。\n\n主路由结果同时保留原始文本诊断与严格pipeline分数。原始M5−M3命中差异的小样本CI见下表，不能因为宽CI而宣称两者等效，更不能凭未通过的严格格式把状态表示判定普遍无用。当前方法没有证明额外价值，也不支持开发复杂中间件；下一阶段应先在新数据上固定更简单/受约束的输出契约和足够预算，再检验与普通摘要的差异。\n'
    ci=pd.read_csv(out/'bootstrap_ci.csv'); selected=ci[(ci.condition=='M5')&(ci.baseline=='M3')&ci.metric.isin(['hit@1','hit@5','pipeline_hit@1','pipeline_hit@5'])]
    from .reporting import effect_table
    text+='\n'+effect_table(selected)+'\n\n原简单字面quote检查可能因嵌套JSON转义/换行而漏报。补充state_decoded_quote_checks.csv只做有界JSON文本解码与空白归一化对照，未执行数据内容；匹配仍不等于蕴含，不匹配也不自动等于幻觉。主分数不随这些后验诊断改变。\n'; (REPORT/'STATE_FORMAT_DIAGNOSIS.md').write_text(text,encoding='utf-8')
    return summary

if __name__=='__main__': print(run())
