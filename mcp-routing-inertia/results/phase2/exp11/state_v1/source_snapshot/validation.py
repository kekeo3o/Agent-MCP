"""Verify saved real results without new inference or overwriting Phase I artifacts."""
import json,subprocess,os,time,logging
import numpy as np
import pandas as pd
from ..common import ROOT,load,dump
from ..metrics import retrieval_metrics
from .core import P2,REPORT,digest,bootstrap,dataset
from .audit import lines
from .statistics import contrast_weights
from .reporting import table,write
from .history import Tokens,components,render

def run(cfg,final=True):
    out=REPORT/'validation'; out.mkdir(parents=True,exist_ok=True); inventory=load(ROOT/'data/metadata/phase2/phase1_frozen_inventory.json'); changed=[]
    for r in inventory:
        p=ROOT/r['path']
        if not p.exists(): changed.append(dict(path=r['path'],reason='missing')); continue
        if r.get('sha256') and digest(p)!=r['sha256']: changed.append(dict(path=r['path'],reason='SHA256 changed'))
        elif not r.get('sha256') and (p.stat().st_size!=r['size'] or p.stat().st_mtime_ns!=r['mtime_ns']): changed.append(dict(path=r['path'],reason='metadata changed; original inventory did not hash this file'))
    dump(out/'phase1_preservation.json',dict(files_checked=len(inventory),changes=changed)); assert not changed,'Phase I preservation failed'
    tests=[]; env=os.environ.copy(); env['TEMP']=env['TMP']=str(ROOT/'.cache/tmp')
    for label,py,cwd in [('research',ROOT/'.venv/Scripts/python.exe',ROOT),('parent',ROOT.parent/'.venv/Scripts/python.exe',ROOT.parent)]:
        r=subprocess.run([str(py),'-m','pytest','-q','--basetemp',str(ROOT/'.cache/tmp'/('phase2_pytest_'+label)),'-o','cache_dir='+str(ROOT/'.cache'/('pytest_phase2_'+label))],cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace'); (out/(label+'_pytest.log')).write_text(r.stdout,encoding='utf-8'); tests.append(dict(suite=label,exit_code=r.returncode,output=r.stdout.strip())); assert r.returncode==0
    tasks,schemas,samples=dataset(cfg); samplemap={(s['task_id'],s['step_id']):s for s in samples}; result_checks=[]
    for exp in ['exp7','exp8','exp9']:
        run=P2/exp/'main_v1'; f=pd.read_parquet(run/'per_sample_results.parquet'); duplicates=int(f.duplicated([x for x in ['task_id','step_id','router','representation','condition','mapping_seed','repetition'] if x in f]).sum()); assert duplicates==0
        bad=0
        for r in f.to_dict('records'):
            ranking=list(r['ranking']); s=samplemap[(r['task_id'],r['step_id'])]
            assert len(ranking)==len(set(ranking)) and set(ranking)==set(tasks[r['task_id']]['enabled_tools'])
            m=retrieval_metrics(ranking,s['reference_next_tool_set'],[1,3,5]); bad+=int(any(not np.isclose(m[k],r[k]) for k in ['hit@1','hit@3','hit@5','mrr','reference_rank']))
        assert bad==0
        result_checks.append(dict(experiment=exp,rows=len(f),samples=f[['task_id','step_id']].drop_duplicates().shape[0],duplicate_rows=duplicates,metric_mismatches=bad,max_input_tokens=int(f.max_input_tokens.max())))
    f=pd.read_parquet(P2/'exp7/main_v1/per_sample_results.parquet'); saved=pd.read_csv(P2/'exp7/main_v1/factorial_bootstrap_ci.csv'); ci_checks=0
    for r in saved[saved.primary].to_dict('records'):
        g=f[(f.router==r['router'])&(f.representation=='R1')&(f['group']==r['subgroup'])]; p=g.pivot(index=['task_id','step_id'],columns='condition',values=r['metric']); ix=tuple('IAO'.index(x) for x in r['factor'].split('x')); delta=sum(p[c]*w for c,w in contrast_weights(ix).items()); b=bootstrap(delta,p.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])
        assert all(np.isclose(b[k],r[k]) for k in ['effect','ci_low','ci_high','p_value']); ci_checks+=1
    llm_checks=[]
    qtok=Tokens(ROOT/'.cache/phase2/qwen_tokenizer.json'); expected_histories={}; expected_menus={}
    for name in ['smoke_v2','smoke_v3','formal_v1','repetition_v1','repetition_v2','identity_v1','identity_v2','budget_sensitivity_v1']:
        run=P2/'exp10'/name
        if not (run/'per_sample_results.parquet').exists(): continue
        f=pd.read_parquet(run/'per_sample_results.parquet'); seen=set(); missing=0; prompt_mismatch=0; metric_mismatch=0; prefix_checked=0
        for r in lines(run/'llm_router_outputs.jsonl'):
            k=(r['task_id'],r['step_id'],r['condition'],r.get('menu_seed',0)); assert k not in seen; seen.add(k)
            u=json.loads(r['payload']['messages'][1]['content']); assert set(u)=={'original_user_task','completed_history_data','candidate_tools'}; assert u['original_user_task']==tasks[r['task_id']]['user_query']; assert len(u['candidate_tools'])==len(tasks[r['task_id']]['enabled_tools'])
            if name=='formal_v1':
                from .llm import G,compact_ids,menu_for
                sk=(r['task_id'],r['step_id'])
                if sk not in expected_histories: expected_histories[sk]=components(tasks[sk[0]]['batches'][:sk[1]],cfg['llm']['budgets'],qtok)[0]
                assert u['completed_history_data']==render('',expected_histories[sk],G[r['condition']]).strip(),'Saved formal input differs from strictly completed history prefix'
                mk=(sk[0],r['menu_seed'])
                if mk not in expected_menus:
                    mapping=compact_ids(sorted(tasks[sk[0]]['enabled_tools']),23,sk[0]); menu,_=menu_for(tasks[sk[0]],schemas,mapping,r['menu_seed'],qtok,cfg); expected_menus[mk]=(mapping,menu)
                mapping,menu=expected_menus[mk]
                assert mapping==r['candidate_mapping'] and menu==u['candidate_tools'],'Candidate mapping/menu mismatch'
                prefix_checked+=1
            actual=(r.get('raw_response') or {}).get('usage',{}).get('prompt_tokens')
            prompt_mismatch+=int(actual is not None and actual!=r['prompt_tokens_estimate']); missing+=int(actual is None)
            assert r['prompt_tokens_estimate']+r['payload']['max_tokens']<=cfg['llm']['context_length']
        for r in f.to_dict('records'):
            ranking=list(r['ranking']); targets=set(samplemap[(r['task_id'],r['step_id'])]['reference_next_tool_set'])
            for k in [1,3,5]: metric_mismatch+=int(r[f'hit@{k}']!=int(bool(targets&set(ranking[:k]))))
            if not r['valid']: assert not ranking
        assert not prompt_mismatch and not metric_mismatch
        llm_checks.append(dict(run=name,attempts=len(f),saved_raw_records=len(seen),invalid=int((~f.valid.astype(bool)).sum()),prompt_token_mismatches=prompt_mismatch,missing_usage=missing,metric_mismatches=metric_mismatch,exact_completed_prefix_and_menu_verified=prefix_checked))
    state=P2/'exp11/state_v1'
    if (state/'extractions.jsonl').exists():
        for r in lines(state/'extractions.jsonl'):
            u=json.loads(r['payload']['messages'][1]['content']); assert set(u)=={'original_user_task','completed_history_data'}
    dump(out/'result_checks.json',dict(retrieval=result_checks,llm=llm_checks,bootstrap_primary_recomputed=ci_checks,tests=tests))
    hashes={str(p.relative_to(ROOT)):digest(p) for p in ROOT.glob('configs/phase2*.json')}; hashes.update({str(p.relative_to(ROOT)):digest(p) for p in (ROOT/'routing_inertia/phase2').glob('*.py')}); dump(out/'final_source_config_hashes.json',hashes)
    write('VALIDATION.md','# Phase II 实际验证\n\n'+table(pd.DataFrame(result_checks))+'\n\n'+table(pd.DataFrame(llm_checks))+'\n\nPhase I冻结清单复查：'+str(len(inventory))+'个文件，无已检测变更。重要旧结果/报告/代码按SHA256验证，未哈希文件按大小与mtime验证；不把后者称逐字节证明。正式Exp7主端点从原始完整排序重新计算，'+str(ci_checks)+'个效应/CI/p一致。实际输入特征等价、字段不变性和逐轮保留见audits目录。\n\n'+ '\n\n'.join('### '+r['suite']+' pytest\n\n```text\n'+r['output']+'\n```' for r in tests)+'\n\n## 实际命令\n\n```powershell\n.\\.venv\\Scripts\\python.exe run_phase2.py preflight --config configs/phase2_full.json\n.\\.venv\\Scripts\\python.exe run_phase2.py exp7 --name main_v1 --config configs/phase2_full.json\n.\\.venv\\Scripts\\python.exe run_phase2.py stats --experiment exp7 --name main_v1\n.\\.venv\\Scripts\\python.exe run_phase2.py exp8 --name main_v1\n.\\.venv\\Scripts\\python.exe run_phase2.py stats --experiment exp8 --name main_v1\n.\\.venv\\Scripts\\python.exe run_phase2.py exp9 --name main_v1\n.\\.venv\\Scripts\\python.exe run_phase2.py stats --experiment exp9 --name main_v1\n.\\.venv\\Scripts\\python.exe run_phase2.py llm --mode formal --name formal_v1 --config configs/phase2_llm_formal.json\n.\\.venv\\Scripts\\python.exe -m routing_inertia.phase2.audit\n.\\.venv\\Scripts\\python.exe scripts/phase2_followup_queue.py\n.\\.venv\\Scripts\\python.exe run_phase2.py reports\n.\\.venv\\Scripts\\python.exe -m routing_inertia.phase2.validation\n```\n\n运行名已存在时不会覆盖。严格恢复要求配置及核心源码SHA相同；若改了代码需显式新运行。每个运行source_snapshot为实际启动源码，后续分析/报告另存源码hash，不伪称所有文件始终相同。\n\n## 失败与修正\n\n官方模型首次整文件GET停滞0字节，改为验证Content-Range的并行公开分段下载并校验官方LFS SHA；无模型替换。旧llama.cpp中文argv模型加载失败，改工作区相对ASCII文件名；0生成。smoke_v2格式无效12/40均保留，smoke_v3为显式短ID新协议，不修复旧响应。MultiIndex统计错误修复后仅重算保存输出；数学估计与模型输入未改。公开旧server README路径404改官方tools/server目录，错误记录保留。首次audit日志重定向因目录不存在未启动Python，创建project-local logs/phase2后运行；未影响实验结果。\n\n无付费API、外部推理、训练或真实业务操作。所有模型HTTP实验仅使用127.0.0.1；测试不访问外部推理服务。下载的工具内容/公开代码未执行。新增数据/模型/临时目录均在项目内；本轮未读取不相关个人文件。父项目MCP1.30.0未升级，研究venv沿用原锁版本。项目无.git，不伪造commit：数据/模型revision与代码配置SHA见run_config及validation清单。\n')
    p=REPORT/'VALIDATION.md'; text=p.read_text(encoding='utf-8'); text=text.replace('新增数据/模型/临时目录均在项目内；','新增正式数据、模型与实验缓存位于项目内；早期直接pytest未在Python启动前固定临时根目录，已确认1个synthetic fixture写入系统临时目录，违反目录约束，捕获临时文件总数未记录。后续验证在启动子进程前固定TEMP/TMP、basetemp与cache_dir，未删除工作区外文件。详见TEST_TEMP_DEVIATION.md；')
    p.write_text(text+'\n\n控制实验repetition_v1在预处理可空description时中断，112条已保存输出全部保留；repetition_v2将真实null规范化为空字符串（不编造描述），相同payload复用原始缓存，不重试无效模型输出。详见control_recovery_status与失败run/failure.json。\n',encoding='utf-8')
    return result_checks,llm_checks

if __name__=='__main__': print(run(load(ROOT/'configs/phase2_full.json')))
