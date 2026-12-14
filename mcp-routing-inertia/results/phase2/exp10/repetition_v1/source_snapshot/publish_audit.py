"""Publish final actual-input audits; preserve initial preflight versions separately."""
from collections import Counter,defaultdict
import json,re,shutil
import pandas as pd
from ..common import ROOT,load,dump
from ..retrieval import tokenize,INSTRUCTION
from .core import P2,REPORT,key
from .history import Tokens
from .audit import lines

def run(cfg):
    initial=REPORT/'preflight_initial'; initial.mkdir(exist_ok=True)
    for name in ['history_input_audit.csv','effective_history_length.csv','input_equivalence_matrix.csv','phase2_preflight.md']:
        p=REPORT/name
        if p.exists() and not (initial/name).exists(): shutil.copyfile(p,initial/name)
    tok=Tokens(); tasks=load(ROOT/'data/processed/atlas_tasks.json'); rows=[]; effective=pd.read_csv(REPORT/'audits/effective_history_length.csv').to_dict('records'); invariance=defaultdict(set)
    for exp,name in [('exp7','main_v1'),('exp8','main_v1'),('exp9','main_v1'),('exp7','atomic_identity_v1')]:
        out=P2/exp/name
        if not (out/'input_audit.jsonl').exists(): continue
        atomic=name=='atomic_identity_v1'; existing=None
        if not atomic:
            existing=pd.read_csv(REPORT/'audits'/(exp+'_model_input_hashes.csv')); records=iter(existing.to_dict('records'))
        else:
            menus={}
            for m in lines(out/'menus.jsonl'): menus[m['task_id']]=(key(m['native_tools'],m['actual_document_texts']),set(w for t in m['actual_document_texts'] for w in tokenize(t)))
        for r in lines(out/'input_audit.jsonl'):
            texts=r['actual_inputs']; q=tasks[r['task_id']]['user_query']; preserved=all(text.startswith(q) for text in texts); assert preserved
            if atomic:
                mh,vocab=menus[r['task_id']]; bf=[sorted((w,n) for w,n in Counter(tokenize(t)).items() if w in vocab) for t in texts]; df=[list(tok.t.encode(INSTRUCTION+t,add_special_tokens=True).ids)[:512] for t in texts]
                row=dict(experiment=exp,task_id=r['task_id'],step_id=r['step_id'],representation=r['representation'],condition=r['condition'],mapping_seed=r['mapping_seed'],input_hash=r['input_hash'],bm25_feature_hash=key(mh,bf,[1]),bge_feature_hash=key(mh,df,[1]),max_input_tokens=max(r['input_tokens']),parts=len(texts),repetition=None)
                if r['condition']=='F111':
                    for a in r['field_audit']: effective.append(dict(task_id=r['task_id'],step_id=r['step_id'],representation='R3_atomic',**a))
            else:
                row=next(records); assert (row['task_id'],row['step_id'],row['condition'])==(r['task_id'],r['step_id'],r['condition'])
            row.update(run=name,user_preserved=preserved,max_input_characters=max(map(len,texts)),total_input_characters=sum(map(len,texts)),total_input_tokens=sum(r['input_tokens'])); rows.append(row)
            if exp=='exp7' and r['representation']=='R2':
                for round_index,text in enumerate(texts[1:]):
                    content=text[len(q):]
                    sections=re.findall(r'(?:^|\n\n)(Tool identity|Past arguments|Past observations):\n(.*?)(?=\n\n(?:Tool identity|Past arguments|Past observations):\n|$)',content,re.S)
                    for label,value in sections:
                        field={'Tool identity':'I','Past arguments':'A','Past observations':'O'}[label]; invariance[(r['task_id'],r['step_id'],round_index,field)].add(key(value)); assert tok.n(value)<=cfg['budgets'][field]
                        if r['condition']=='F111': effective.append(dict(task_id=r['task_id'],step_id=r['step_id'],representation='R2',field=field,retained_tokens=tok.n(value),budget=cfg['budgets'][field],retained_rounds=[round_index],source_rounds=1,content_hash=key(value),raw_tokens=None,truncated=None))
    f=pd.DataFrame(rows); f.to_csv(REPORT/'history_input_audit.csv',index=False); pd.DataFrame(effective).to_csv(REPORT/'effective_history_length.csv',index=False)
    original=pd.read_csv(REPORT/'audits/input_equivalence_matrix.csv'); eq=original[original.experiment!='exp7'].to_dict('records'); counts=defaultdict(lambda:[0,0]); main=f[f.experiment=='exp7']
    for _,g in main.groupby(['task_id','step_id']):
        rec=g.sort_values(['representation','condition']).to_dict('records')
        for i,a in enumerate(rec):
            for b in rec[i+1:]:
                c1=a['representation']+':'+a['condition']; c2=b['representation']+':'+b['condition']
                for feature,column in [('actual_text','input_hash'),('bm25_features','bm25_feature_hash'),('bge_token_ids','bge_feature_hash')]:
                    counts[(feature,c1,c2)][0]+=int(a[column]==b[column]); counts[(feature,c1,c2)][1]+=1
    for (feature,c1,c2),(equal,n) in counts.items(): eq.append(dict(experiment='exp7',feature=feature,condition1=c1,condition2=c2,equal_inputs=equal,paired_samples=n,equal_fraction=equal/n))
    pd.DataFrame(eq).to_csv(REPORT/'input_equivalence_matrix.csv',index=False); violations=sum(len(h)>1 for h in invariance.values()); assert violations==0
    check=dict(actual_input_records=len(f),all_original_queries_preserved=bool(f.user_preserved.all()),max_retrieval_input_tokens=int(f.max_input_tokens.max()),R2_field_invariance_violations=violations,R2_round_field_groups=len(invariance),initial_versions_preserved=str(initial.relative_to(ROOT)),identity_scope='I is explicit field only; residual identities in A/O/descriptions remain')
    dump(REPORT/'audits/final_published_audit.json',check)
    (REPORT/'phase2_preflight.md').write_text('# Phase II 最终实际输入审计\n\n'+json.dumps(check,ensure_ascii=False,indent=2)+'\n\n本文件来自实际main_v1及atomic_identity_v1输入；初始preflight原版移存preflight_initial，未删除。源轨迹只使用batches[:step_id]；严格LLM前缀及菜单验证另见VALIDATION。history_input_audit包含实际输入/模型特征hash、字符与token、候选版本信息、原查询保留标记，完整输入见各run/input_audit.jsonl。任意两条可按相同任务步骤和模型特征hash直接比较，不同hash不保证不同的语义表征。R3身份片段缺陷及完整名称补充条件见REPRESENTATION_AUDIT_AMENDMENT。R2逐轮单独预算，总计算量不同，不是纯长度实验。\n',encoding='utf-8')
    return check

if __name__=='__main__': print(run(load(ROOT/'configs/phase2_full.json')))
