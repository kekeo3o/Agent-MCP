"""Organize completed artifacts; preserve original runs and build integrity checks."""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
import numpy as np
from routing_inertia.common import ROOT,PROCESSED,load,dump,sha
from routing_inertia.report import generate,table
from routing_inertia.metrics import bootstrap_paired

def link(source,target):
    if target.exists(): return
    try: os.link(source,target)
    except OSError: shutil.copyfile(source,target)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--atlas',default='atlas_full_v2'); p.add_argument('--toolret',default='toolret_full'); p.add_argument('--bm25-run-name',default='bm25_full_crosscheck'); a=p.parse_args()
    atlas=ROOT/'results'/a.atlas; tr=ROOT/'results'/a.toolret
    f=pd.read_parquet(atlas/'per_sample_results.parquet'); summary=pd.read_csv(atlas/'paired_summary.csv')
    mechanism=f[(f.view=='full')&(f['mode']=='concat')&(f.split=='test')&(f.history_cap==load(atlas/'run_config.json')['config']['primary_history_token_cap'])&(f['group']=='switch')&(f.condition.isin(['H4','H5']))].copy()
    for variable,upper in [('previous_streak',3),('previous_tool_count',3),('history_length',6)]:
        mechanism['bin']=mechanism[variable].clip(upper=upper).astype(str).replace({str(upper):str(upper)+'+'})
        rows=[]
        for (router,condition,b),g in mechanism.groupby(['router','condition','bin']):
            ci=bootstrap_paired(g,'inertia_rank',2000,0)
            rows.append(dict(router=router,condition=condition,bin=b,n_samples=len(g),n_tasks=g.task_id.nunique(),inertia_rate=g.inertia_rank.mean(),ci_low=ci['ci95'][0],ci_high=ci['ci95'][1],mean_previous_promotion=g.previous_promotion.mean(),mean_reference_demotion=g.reference_demotion.mean()))
        pd.DataFrame(rows).to_csv(atlas/f'mechanism_{variable}.csv',index=False)
    for name,description,columns in [('exp3_history','History gain/harm and reference matching',['router','condition','group','n_samples','hit@1','hit@5','mrr','gain@1','harm@1']),('exp4_inertia','Diagnostic routing rank inertia; not execution errors',['router','condition','group','n_samples','inertia_rank','inertia_exit_at1','previous_overtakes'])]:
        out=atlas/name; out.mkdir(exist_ok=True)
        for file in ['per_sample_results.parquet','per_sample_results.csv','run_config.json','execution.log','paired_bootstrap.json']:
            link(atlas/file,out/file)
        summary.to_csv(out/'summary.csv',index=False)
        dump(out/'metrics.json',dict(status='completed',scope=description,shared_raw_results='../per_sample_results.parquet',rows=len(f),n_tasks=f.task_id.nunique()))
    checks={}
    b=pd.read_csv(ROOT/'results'/a.bm25_run_name/'per_sample_results.csv')
    cap=load(atlas/'run_config.json')['config']['primary_history_token_cap']
    matched=f[(f.view=='full')&(f.router=='bm25')&(f['mode']=='concat')&(f.history_cap==cap)].merge(b,on=['task_id','step_id','condition'],suffixes=('_unified','_independent'))
    assert len(matched)>0,'No matching independent BM25 records; provide a matching --bm25-run-name'
    checks['full_bm25_crosscheck']=dict(rows=len(matched),ranking_mismatches=int((matched.ranking_unified!=matched.ranking_independent).sum()))
    checks['actual_model_truncation_rows']=int(f.actual_model_truncated.sum()); checks['user_truncation_rows']=int(f.user_truncated.sum())
    checks['unique_inputs_user_truncated']=f[['task_id','step_id','condition','history_cap','user_truncated']].drop_duplicates().user_truncated.sum().item()
    checks['cases']=len(load(atlas/'review_cases.json'))
    if (atlas/'model_input_length_audit.json').exists(): checks['logical_model_input_lengths']=load(atlas/'model_input_length_audit.json')
    tasks=load(PROCESSED/'atlas_tasks.json'); schemas=load(PROCESSED/'atlas_schemas.json')
    audit=pd.read_csv(PROCESSED/'document_token_audit.csv'); lookup={(r.tool_id,r.view):r.truncated_at_512 for r in audit[audit.dataset=='atlas_schema'].itertuples()}
    if (tr/'exp2_description/per_sample_results.parquet').exists():
        d=pd.read_parquet(tr/'exp2_description/per_sample_results.parquet')
        z=f[(f.view=='full')&(f.condition=='H0')&(f['mode']=='concat')&(f.history_cap==384)].merge(d[d.view=='full'],on=['task_id','step_id','router'],suffixes=('_history','_description'))
        checks['exp2_H0_crosscheck']=dict(rows=len(z),ranking_mismatches=int((z.ranking_history!=z.ranking_description).sum()))
        d['no_candidate_truncation_all_views']=d.task_id.map(lambda tid:not any(lookup[(x,v)] for x in tasks[tid]['enabled_tools'] for v in ['full','normalized','original']))
        d.groupby(['split','router','view','no_candidate_truncation_all_views'])[['hit@1','hit@5','mrr','rank_change','top5_jaccard','spearman','kendall']].agg(['mean','count']).to_csv(tr/'exp2_description/truncation_control.csv')
        from scipy.stats import spearmanr,kendalltau
        norm=d[d.view=='normalized'].merge(d[d.view=='full'],on=['task_id','step_id','router','split'],suffixes=('_normalized','_full')); pair_rows=[]
        for r in norm.to_dict('records'):
            left=json.loads(r['ranking_full']); right=json.loads(r['ranking_normalized']); lp={x:i for i,x in enumerate(left)}; rp={x:i for i,x in enumerate(right)}
            pair_rows.append(dict(task_id=r['task_id'],step_id=r['step_id'],router=r['router'],split=r['split'],both_views_without_candidate_truncation=not any(lookup[(x,v)] for x in tasks[r['task_id']]['enabled_tools'] for v in ['full','normalized']),reference_rank_delta=r['reference_rank_normalized']-r['reference_rank_full'],hit1_delta=r['hit@1_normalized']-r['hit@1_full'],mrr_delta=r['mrr_normalized']-r['mrr_full'],top5_jaccard=len(set(left[:5])&set(right[:5]))/len(set(left[:5])|set(right[:5])),spearman=float(spearmanr([lp[x] for x in left],[rp[x] for x in left]).statistic),kendall=float(kendalltau([lp[x] for x in left],[rp[x] for x in left]).statistic)))
        pf=pd.DataFrame(pair_rows); pf.to_csv(tr/'exp2_description/full_vs_normalized_per_sample.csv',index=False)
        pf.groupby(['split','router','both_views_without_candidate_truncation'])[['reference_rank_delta','hit1_delta','mrr_delta','top5_jaccard','spearman','kendall']].agg(['mean','count']).to_csv(tr/'exp2_description/full_vs_normalized_summary.csv')
        pair_ci=[]
        for (router,clean),g in pf[pf.split=='test'].groupby(['router','both_views_without_candidate_truncation']):
            for metric in ['hit1_delta','mrr_delta']:
                pair_ci.append(dict(router=router,both_views_without_candidate_truncation=bool(clean),metric=metric,**bootstrap_paired(g,metric,2000,0)))
        dump(tr/'exp2_description/full_vs_normalized_bootstrap.json',pair_ci)
    if (tr/'exp1_scale/per_sample_results.parquet').exists():
        scales=pd.read_parquet(tr/'exp1_scale/per_sample_results.parquet'); contrasts=[]
        from routing_inertia.toolret_experiment import scale_plots
        from routing_inertia.analysis import uncertainty
        scale_plots(scales,tr/'exp1_scale')
        u=scales[scales.scheme=='full'].copy().assign(condition='H5',view='toolret',mode='single_step',history_cap=0,group='single_step')
        u['ranking']=u['top10']; u['previous_exposure@1']=0
        uncertainty(u,tr/'exp5_toolret')
        from routing_inertia.retrieval import order
        from routing_inertia.metrics import retrieval_metrics
        tool_index=load(tr/'exp1_scale/tool_index.json'); checked=0
        for row in scales.sample(24,random_state=0).to_dict('records'):
            raw_path=(tr/'exp1_scale/raw_rankings'/row['raw_file']).resolve()
            assert raw_path.is_relative_to((tr/'exp1_scale/raw_rankings').resolve())
            with np.load(raw_path,allow_pickle=False) as raw:
                candidates=raw[row['raw_key']+'_candidates']; score=raw[row['raw_key']+'_'+row['router']+'_scores']; ranked=raw[row['raw_key']+'_'+row['router']+'_ranking']
                assert np.array_equal(candidates[order(score)],ranked)
                assert len(candidates)==row['candidate_count']
                expected=retrieval_metrics([tool_index[i] for i in ranked],json.loads(row['targets']))
                assert all(abs(expected[m]-row[m])<1e-10 for m in expected)
                checked+=1
        checks['toolret_raw_ranking_metric_roundtrip']=dict(sampled_records=checked,mismatches=0,seed=0)
        for router in ['bm25','bge','hybrid']:
            for scheme in ['target_similar','query_similar']:
                for large_scheme,large_size in [('random',5000),('full',44453)]:
                    for metric in ['recall@5','mrr']:
                        small=scales[(scales.router==router)&(scales.scheme==scheme)&(scales.candidate_count==50)&(scales.split=='test')].groupby('task_id')[metric].mean()
                        big=scales[(scales.router==router)&(scales.scheme==large_scheme)&(scales.candidate_count==large_size)&(scales.split=='test')].groupby('task_id')[metric].mean()
                        paired=(small-big).rename('delta').reset_index()
                        contrasts.append(dict(router=router,small_scheme=scheme,small_size=50,large_scheme=large_scheme,large_size=large_size,metric=metric,**bootstrap_paired(paired,'delta',2000,0)))
        dump(tr/'exp1_scale/small_similar_vs_large_random.json',contrasts)
        la=load(PROCESSED/'toolret_label_audit.json'); bad_queries={x['query_id'] for x in la['name_differences']}
        scales['label_embedded_name_mismatch']=scales.task_id.isin(bad_queries)
        scales.groupby(['split','router','scheme','candidate_count','label_embedded_name_mismatch'])[['recall@1','recall@5','mrr']].agg(['mean','count']).to_csv(tr/'exp1_scale/label_document_sensitivity.csv')
    # Selection/dependency evidence from actual completed rows.
    checks['task_split_disjoint']=all(g['split'].nunique()==1 for _,g in f.groupby('task_id'))
    dump(ROOT/'reports/integrity_checks.json',checks)
    # Exp6 gate: primary full-interaction H5 must show clear Repeat benefit and Switch loss
    # in both independent retrieval families; do not use name-only harm as a substitute.
    ci=load(atlas/'paired_bootstrap.json'); passed=[]
    for router in ['bm25','bge']:
        rows=[x for x in ci if x['view']=='full' and x['router']==router and x['condition']=='H5' and x['mode']=='concat' and x['split']=='test' and x['metric']=='hit@1_delta']
        by={x['group']:x for x in rows}
        if 'repeat' in by and 'switch' in by and by['repeat']['ci95'][0]>0 and by['switch']['ci95'][1]<0: passed.append(router)
    gate=dict(status='not_run' if len(passed)<2 else 'eligible_pending_implementation',primary_comparison='H5 concat full-schema test vs H0',criterion='Both BM25 and BGE: paired task bootstrap Repeat delta lower CI > 0 AND Switch delta upper CI < 0',passing_routers=passed,reason='Do not build mitigation for a broad harmful-history hypothesis without clear cross-family support. Rank-event existence and mean Switch harm are distinct. H1/H4 identity-only findings remain diagnostic leads.')
    dump(atlas/'exp6_decision.json',gate)
    generate(a.atlas,a.toolret)
    # Descriptive Exp6 status is explicit, and can be revised only by executing a new run.
    with (ROOT/'reports/EXPERIMENT_REPORT.md').open('a',encoding='utf-8') as handle:
        handle.write('\n## Exp 6 决策\n\n'+json.dumps(gate,ensure_ascii=False,indent=2)+'\n\n门槛是本探索阶段的保守工程决策，并非预注册研究结论。未开展的方法不能报告有效性。H3、dedup_names、separate_rrf 已作为诊断性消融运行，但没有开发集调参后再独立测试的mitigation结论。\n')
    tests=load(ROOT/'reports/validation_results.json') if (ROOT/'reports/validation_results.json').exists() else []
    validation='# 实际执行与验证\n\n'
    validation+='## 测试\n\n'+table(pd.DataFrame([dict(environment=x['name'],returncode=x['returncode'],command=' '.join(x['command'])) for x in tests]))
    validation+='\n原始stdout/stderr分别在pytest_parent.log和pytest_research.log；parent测试含真实synthetic stdio MCP集成和离线HTTP transport。研究测试包括并行前缀不可见、目标参数/返回突变不改变输入、身份消融只移除显式字段、多标签Recall/Hit区别、惯性方向、任务级bootstrap、真实数据前缀与任务split检查、长历史任务保留。\n'
    validation+='\n## 实际结果交叉核对\n\n```json\n'+json.dumps(checks,ensure_ascii=False,indent=2)+'\n```\n'
    validation+='\n拼接与双路编码的逻辑模型输入按保存的真实文本重新计数。双路编码的query/history各自加BGE instruction，分别记录token/字符列表、最大单路长度和总长度；缓存向量不被当作每次重新执行或计费usage。旧concat预算长度保留为budgeted_concat_input_*，原始长度版本的CSV/Parquet也保留。所有rankings/scores/目标和检索指标已断言不变。服务器缺失schema前缀回归审计确认当前样本0项变化。\n'
    validation+='\n## 运行与已解决问题\n\n- 创建独立Python3.11环境；CUDA wheel公开下载较慢，最终安装成功，BGE全程本地RTX2060运行，无付费API。\n- 首次模型API/gist历史资源下载有SSL EOF；重新读取同一公开资源成功，后来下载器加入4次有记录的网络重试，不是模型/菜单fallback。\n- 官方gist最新版本缺失schema，检查历史恢复原作者快照；报告真实名称匹配与参数键差异。\n- 初次从父目录收集子项目测试找不到包，增加子项目pytest.ini后通过；父目录旧pytest缓存有权限warning，最终验证缓存/临时目录显式放入项目。\n- atlas_full初次全量运行中断以增加等价token缓存，部分记录保留，termination.json标记；正式完整运行是atlas_full_v2，没有把中断记录合并计入正式率。\n- 原始长文本token计数会触发tokenizer超长提示；正式输入的actual_model_truncated另行核对，不能把计数提示当作实际送入模型超长。\n- 所有超参数在configs中；dev/test按任务固定，随机候选seed0/1/2，完整原始排名、得分、模型版本、源码/数据哈希均保留。项目无.git，commit为null，未伪造commit。\n- 运行中仅做缓存/安全文件名/报告导出等工程改进，run_config记录启动时源码哈希；最终源码哈希和processed文件哈希另外记录。输入/候选/评分规则没有在配对条件之间修改。独立全量BM25与Exp2 H0对照提供结果等价检查。\n'
    validation+='\n### 路径约束执行偏差\n\n首轮父项目测试未重定向TEMP/TMP，其tempfile.TemporaryDirectory使用系统默认临时位置并自动清理；这轮未满足“所有写入限制在工作区内”的要求。首次绘图也未显式指定Matplotlib缓存目录，不能保证该轮第三方缓存全部在项目内。之后统一设置项目内TEMP/TMP、pytest basetemp及MPL/HF/TORCH缓存。没有主动操作工作区外已有的业务/实验室文件；未为了清理缓存再删除工作区外内容。依赖安装、模型和公开数据始终保存在项目内。\n'
    validation+='\n## 实际命令\n\n```powershell\n./.venv/Scripts/python.exe bootstrap_download.py\n./.venv/Scripts/python.exe run.py profile\n./.venv/Scripts/python.exe scripts/bm25_preflight.py\n./.venv/Scripts/python.exe scripts/bm25_preflight.py --config configs/full.json --run-name bm25_full_crosscheck\n./.venv/Scripts/python.exe run.py history --config configs/pilot.json --run-name atlas_pilot\n./.venv/Scripts/python.exe run.py history --config configs/full.json --run-name atlas_full_v2\n./.venv/Scripts/python.exe run.py analyze --config configs/full.json --run-name atlas_full_v2\n./.venv/Scripts/python.exe run.py toolret --config configs/full.json --run-name toolret_full\n./.venv/Scripts/python.exe scripts/audit_documents.py\n./.venv/Scripts/python.exe scripts/validate.py\n./.venv/Scripts/python.exe scripts/finalize.py\n```\n\n已存在run不会覆盖，复现须新--run-name。当前统计是探索性离线reference matching；不声称训练路由器、LLM决策、真实执行、安全越权或论文复现。\n'
    (ROOT/'reports/VALIDATION.md').write_text(validation,encoding='utf-8')
    # Profile per-task records and flat summary.
    ep=ROOT/'results/exp0'; taskrows=[dict(task_id=tid,enabled_count=len(t['enabled_tools']),batches=len(t['batches']),calls=sum(len(b['calls']) for b in t['batches']),schema_complete=set(t['enabled_tools'])<=schemas.keys()) for tid,t in tasks.items()]
    pd.DataFrame(taskrows).to_csv(ep/'per_sample_results.csv',index=False)
    profile=load(ep/'dataset_profile.json'); pd.DataFrame([dict(dataset='atlas',tasks=profile['atlas']['tasks_parsed'],samples=profile['atlas']['batch_samples']),dict(dataset='toolret',tasks=profile['toolret']['queries'],samples=profile['toolret']['tools'])]).to_csv(ep/'summary.csv',index=False)
    if (ROOT/'profile_execution.log').exists(): shutil.copyfile(ROOT/'profile_execution.log',ep/'execution.log')
    hashes={str(p.relative_to(ROOT)):sha(p) for parent in [ROOT/'routing_inertia',ROOT/'scripts',ROOT/'configs',ROOT/'data/processed'] for p in parent.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    hashes.update({p.name:sha(p) for p in ROOT.glob('requirements*') if p.is_file()})
    dump(ROOT/'reports/final_source_hashes.json',hashes)
    snapshot=ROOT/'data/metadata/final_source_snapshot'
    for parent in [ROOT/'routing_inertia',ROOT/'scripts',ROOT/'configs']:
        for pth in parent.rglob('*'):
            if pth.is_file() and '__pycache__' not in pth.parts:
                target=snapshot/pth.relative_to(ROOT); target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(pth,target)
    for pth in list(ROOT.glob('requirements*'))+[ROOT/'run.py',ROOT/'bootstrap_download.py',ROOT/'README.md',ROOT/'AGENTS.md']:
        shutil.copyfile(pth,snapshot/pth.name)
    dump(ROOT/'reports/artifact_manifest.json',{str(p.relative_to(ROOT)):sha(p) for p in (ROOT/'reports').glob('*') if p.is_file() and p.name!='artifact_manifest.json'})
    print(json.dumps(checks,ensure_ascii=True,indent=2)); print(json.dumps(gate,ensure_ascii=True,indent=2))

if __name__=='__main__': main()
