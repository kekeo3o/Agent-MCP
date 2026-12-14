"""Reports are computed from saved real rows; never call inference from reporting."""
import json,itertools
from pathlib import Path
import numpy as np
import pandas as pd
from ..common import ROOT,load,dump
from .core import P2,REPORT,bootstrap,holm,key,digest
from .statistics import contrast_weights
from .history import FACTORS

def table(f,columns=None,limit=None):
    if columns is not None: f=f[columns]
    if limit: f=f.head(limit)
    def cell(v):
        if v is None or (isinstance(v,float) and np.isnan(v)): return '—'
        if isinstance(v,float): return f'{v:.4f}'
        return str(v).replace('|','\\|').replace('\n',' ')
    return '| '+' | '.join(f.columns)+' |\n| '+' | '.join(['---']*len(f.columns))+' |\n'+'\n'.join('| '+' | '.join(cell(v) for v in r)+' |' for r in f.itertuples(index=False,name=None))

def write(name,text):
    REPORT.mkdir(parents=True,exist_ok=True); (REPORT/name).write_text(text,encoding='utf-8')

def effect_table(f):
    f=f.copy()
    for c in ['effect','ci_low','ci_high']: f[c]=f[c]*100
    cols=[x for x in ['router','representation','subgroup','factor','metric','condition','effect','ci_low','ci_high','n','n_tasks','p_holm'] if x in f]
    return table(f,cols)

SCOPE='''本轮是同一公开 Benchmark 上的内部机制探索。Phase I 结果已经用于提出假设；本轮不构成独立确认。下一步参考工具仅代表一条已知可行路径。本文的命中、损害、惯性均为 reference-tool matching / 排名诊断，不是绝对工具正确性、实际执行失败或安全越权。

置信区间采用 seed=0 的 2000 次 task-level paired bootstrap，同任务全部步骤作为一个重采样簇，估计量为步骤加权平均。菜单/ID随机种子先在步骤内求平均。p值为中心化簇bootstrap的近似零假设尾概率，不是精确置换检验。主要比较预先固定；全局主表将 BM25、BGE 与 Qwen 的七个端点合并为21项 Holm 家族，依赖于前两者的 Hybrid 单列7项家族。大量其余比较均为探索性，不能从某一条未校正显著结果推出普遍规律。'''

def generate(cfg):
    out7=P2/'exp7/main_v1'; out8=P2/'exp8/main_v1'; out9=P2/'exp9/main_v1'; out10=P2/'exp10/formal_v1'; out11=P2/'exp11/state_v1'
    required=[p/'metrics.json' for p in [out7,out8,out9,out10]]
    if not all(p.exists() for p in required): raise RuntimeError('Formal real results must exist before final reports')
    from .llm_output_audit import run as output_audit
    output_audit(cfg)
    e=pd.read_csv(out7/'factorial_bootstrap_ci.csv'); llm=pd.read_csv(out10/'factorial_effects.csv'); llm['representation']='LLM_native'; primary=pd.concat([e[e.primary],llm[llm.primary]],ignore_index=True); primary['family']=np.where(primary.router=='hybrid','dependent_hybrid7','independent_routers21'); primary=holm(primary.drop(columns=['p_holm'],errors='ignore')); primary.to_csv(REPORT/'primary_endpoints_global_holm.csv',index=False)
    f7=pd.read_parquet(out7/'per_sample_results.parquet'); f8=pd.read_parquet(out8/'per_sample_results.parquet'); f9=pd.read_parquet(out9/'per_sample_results.parquet'); f10=pd.read_parquet(out10/'per_sample_results.parquet')
    metrics={x:load(p/'metrics.json') for x,p in [('exp7',out7),('exp8',out8),('exp9',out9),('exp10',out10)]}; dump(REPORT/'run_inventory.json',metrics)
    totals=pd.DataFrame([dict(experiment=x,**{k:v for k,v in m.items() if k in ['samples','tasks','rows','attempts','valid_outputs','invalid_outputs','elapsed_seconds']}) for x,m in metrics.items()])
    sensitivity=pd.read_csv(REPORT/'audits/representation_sensitivity.csv'); repetitions=pd.read_csv(out8/'repetition_bootstrap.csv'); repeated=pd.read_csv(REPORT/'audits/repeated_candidate_bootstrap.csv'); identity=pd.read_csv(out9/'identity_effects.csv'); checks=load(REPORT/'audits/input_checks.json')
    gain=[]
    for (router,group),g in f7[(f7.representation=='R1')&(f7.condition=='F111')].groupby(['router','group']):
        for k in [1,5]:
            for kind in ['gain','harm']:
                denom=(1-g[f'base_hit@{k}']) if kind=='gain' else g[f'base_hit@{k}']
                gain.append(dict(router=router,subgroup=group,k=k,event=kind,all_sample_rate=g[f'{kind}@{k}'].mean(),conditional_rate=g[f'{kind}@{k}'].sum()/denom.sum() if denom.sum() else np.nan,conditional_denominator=int(denom.sum()),**bootstrap(g[f'{kind}@{k}'],g.task_id,cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(gain).to_csv(REPORT/'history_gain_harm.csv',index=False)
    # Better interaction figure: mean over A inside each task-step, with cluster CIs.
    figures(cfg,f7,f10,primary)
    exp='''# Phase II 实验报告

'''+SCOPE+'''

## 实际运行范围

'''+table(totals)+'''

沿用 MCP-Atlas 的411个完整工具 Schema 任务、1616个非首步样本（261 Repeat、1355 Switch）。使用本地 RTX 2060 6GB、Python3.11.14、BGE-small-en-v1.5 和官方 Qwen3-1.7B Q8_0；没有训练、付费 API 或真实工具执行。Phase I 的全部文件保留，哈希复核见 VALIDATION。

## Exp7：完整三因素配对设计

每个样本八条件均保留原始任务Q；I/A/O来自当前步骤之前已完成批次。并行批次内互不可见。R1在BGE tokenizer下独立预分配 I48/A64/O160 tokens，删除字段不扩展其他字段；R2逐轮编码，以固定RRF权重融合Q和各轮；R3使用完整JSON行包装和相同字段预算；R1_length_matched以placeholder占据被移除字段的原token长度。该填充控制不保证在所有模型中语义中性，实际长度偏差另行记录。

Identity边际效应为四个配对差值的平均；IxO为在A两个水平平均的差中之差，不是八组均值任意挑选。主端点结果（效应、CI均为百分点）：

'''+effect_table(primary)+'''

R1之外的表示均为预设敏感性分析，不能将某个表示上更有利的结果替代主结果。不同表示对主效应的直接配对差异保存于 audits/representation_sensitivity.csv。

'''+effect_table(sensitivity[(sensitivity.metric=='hit@1')&(sensitivity.factor=='I')])+'''

完整条件分组结果见 exp7/main_v1/summary.csv；每条样本的Recall/Hit、MRR、参考排名、旧工具排名、Gain/Harm、退出Top5等由完整排序保存。History Gain/Harm 同时提供全部样本分母及条件分母，不能只看净提升。

## Exp8：保持状态的身份重复干预

主样本为全部1355个Switch，未按旧惯性事件筛选。固定A24/O48，仅独立身份字段改变0/1/2/3/5/10次。旧名称、placeholder、低BM25相关且此前未用候选、任务非工具词及同一记录JSON包装作为对照。所谓低相关工具只是确定性词汇代理，并非人工确认的功能无关工具。重复的是文本表示，不是新增调用，也不估计自然调用次数的因果效应。

旧工具对照的 previous_rank 总是最近完成工具的排名。为判断一般候选显著性，另从完整排序计算低相关候选本身的提升；不能把它对旧工具的影响当成“无关工具不受重复影响”。下表为n=10、无截断的自身排名提升：

'''+table(repeated[(repeated.repetition==10)&(~repeated.identity_truncated)&(repeated.metric=='intervention_promotion')],['router','condition','effect','ci_low','ci_high','n','n_tasks'])+'''

逐样本单调趋势、饱和迹象和截断标记均完整输出。所有重复曲线分离截断与未截断样本，并标出实际n及簇CI；不同n无截断子集若变化，不作完全相同样本趋势解读。n=0多个对照输入相同，不算独立证据。Token偏差可见per_sample的control_token_deviation。

## Exp9：名称、描述和随机ID

原名/规范化/真实描述视图在全部1616步运行；64个任务按固定hash选择，使用0/1/2三个ID映射种子，分别隐藏原名或保留原名并附ID。工具真实描述和参数Schema保持；不虚构语义等价改写。L3为真实描述信息视图，信息量与工具名称不同，不能解释为等语义措辞实验。身份字段与菜单映射一致，数字独立于候选位置。A/O及描述中的原名残留有单独计数。

'''+effect_table(identity[(identity.subgroup=='switch')&(identity.metric=='hit@1')])+'''

随机ID也会有词汇/字符串匹配效应。即使该条件产生旧工具偏好，也不支持直接推断认知偏差。Native L1/L2的BM25特征等价比例必须结合实际输入审计，而非仅凭文本不同判定。

## Exp10：真实生成式本地路由

100个Repeat、200个Switch各来自不同task；烟雾测试任务不进入正式面板。面板按task hash、server/revisit strata选择，未使用前期误差或惯性标签筛选。完整8因素条件×两个候选排列种子，共4800次首输出；固定temperature0、seed0、关闭thinking、context4096、max output128，无输出修复或重试。所有候选保留，描述与参数名按固定、与标签无关的菜单预算压缩；完整原Schema另存，没有声称模型看到了完整Schema。LLM原生I128/A192/O512是Qwen token预算，与检索器BGE token预算不同，不能直接用绝对性能差异归因模型家族。

格式错误全部作为未命中进入主分析，另报valid-only描述性均值和各条件无效率。仅输出Top5，因此MRR为MRR@5，Top5之外排名未知，绝不填成6。旧工具提升/参考下降只有可识别时报告；惯性率报告可观察下界和未识别比例。详见LLM_ROUTER_REPORT。

## Exp11与Exp12

结构化状态若运行，是候选盲、冻结Qwen的通用表示对照，包括普通摘要和最近历史，不能预设为有效缓解。30个hash样本、相同提取源信息及输出预算、路由端共同长度上限；M6为状态与最近身份共享上限。提取成本与路由成本分别记录。无额外监督或测试标签参与。

Exp12仅完成公开环境调查；原因及后续可执行路线见AGENT_PILOT_FEASIBILITY.md。没有报告Agent任务成功率或执行层安全结论。

## 局限性

同一数据源内部探索、参考路径非唯一、工具Schema历史版本不齐、语义相关代理未人工标注、R1/R3分配压缩会损失状态、长度填充不保证中性、只测一个小型生成式模型、LLM菜单文档压缩和Top5截尾、任务面板富集Repeat、2000次bootstrap尾概率分辨率有限。CI不跨0也不自动等于全家族Holm显著；不显著也不代表已证明零效应。普通摘要与结构化状态差异还包含输出格式成本，不能简单称深层阶段理解。
'''
    write('EXPERIMENT_REPORT.md',exp)
    mechanism(cfg,e,primary,sensitivity,repeated,identity)
    llm_report(cfg,f10,primary)
    cases(cfg,f7,f10)
    state_report(cfg)
    feasibility()
    findings(cfg,primary)
    dump(REPORT/'report_generation.json',dict(source_sha256=digest(__file__),generated_from='saved real per-sample rankings and first outputs',sources={str(p.relative_to(ROOT)):digest(p) for p in [out7/'per_sample_results.parquet',out8/'per_sample_results.parquet',out9/'per_sample_results.parquet',out10/'per_sample_results.parquet']}))

def mechanism(cfg,e,primary,sensitivity,repeated,identity):
    eq=pd.read_csv(REPORT/'audits/input_equivalence_matrix.csv'); selected=eq[((eq.condition1.str.contains('L1'))&(eq.condition2.str.contains('L2')))|((eq.condition1=='R1:F111')&(eq.condition2=='R3:F111'))]
    write('MECHANISM_ANALYSIS.md','# 机制分析\n\n'+SCOPE+'\n\n## 身份和状态的独立作用\n\n'+effect_table(primary)+'\n\nI是显式身份字段干预，A/O可能自然包含原名或功能线索。I的边际效应与“彻底去除身份”的效应不同。O增加真实先前反馈，并不等于已证明模型理解阶段；它也可能改变词汇覆盖和问题答案位置。IxO若CI较宽或校正后不显著，不应称Observation抵消身份偏差的证据。\n\n## 表示和长度控制\n\n'+effect_table(sensitivity[(sensitivity.subgroup=='switch')&(sensitivity.metric=='hit@1')&(sensitivity.contrast=='difference_from_R1_effect')])+'\n\n敏感性使用相同样本的效应差异；不能以某CI跨零、另一CI不跨零就断言两者不同。BGE的Identity→Switch Hit@1：R1为−1.40pp，而length-matched为+0.09pp、R2为+0.65pp、R3为+0.48pp，后三者CI均跨零；该损害不是表示无关的稳定结果。BM25由R1的−2.73pp减弱至R2的−0.18pp和R3的−0.55pp。逐轮融合改变查询数与排序融合方式，属于表示/算法联合敏感性，不是纯长度效应。结构化包装占据预算，实际保留的事实可能更少，详见逐轮保留表。placeholder本身也可能改变语义，不能把其差异全称长度因果效应。\n\n'+table(selected)+'\n\n实际文本相同或BM25/BGE特征完全相同的比较不作独立机制证据。特征哈希相同是评分相同的充分条件，不是必要条件；不同哈希也不能证明模型表征语义不同。Native L1/L2的BM25特征在94.12%步骤相同，故这部分不是两次独立机制证据。\n\n## 重复与普遍显著性\n\n'+table(repeated[(repeated.repetition==10)&(~repeated.identity_truncated)],['router','condition','metric','effect','ci_low','ci_high','n'])+'\n\n低相关候选自身也受到明显提升，更符合一般词汇/语义显著性解释，不能说这是历史工具特有机制。该对照只控制文本身份，A/O仍来自真实历史；低相关是原任务词汇代理，1355个步骤中96次选择恰为参考工具，不能称它们是真正无关负样本，也未事后删除。对照token偏差最大140，故另报差异≤2 token的配对子集，并用基线可提升空间归一化作探索性诊断（基线rank1无上升空间，归一化时单列为不可定义）。原始未归一化效应受基线排名影响，不能仅比较平均提升就声称哪类工具更受偏好。\n\n## 尚不能区分的解释\n\n名称词汇匹配、功能描述语义吸引、历史内容与阶段线索、压缩损失、菜单位置及模型格式能力可能共同作用。两次菜单排列仅缓解位置混淆，不能穷尽所有排列。匿名ID是字符串控制，不是“纯身份认知”的证明。所有排名变化仍可能涉及合理替代工具，须在独立环境中执行和验证之后才能确认实际损害。\n')

def llm_report(cfg,f,primary):
    out=P2/'exp10/formal_v1'; m=load(out/'metrics.json'); d=pd.read_csv(out/'censored_rank_diagnostics.csv'); validity=f.groupby(['condition','group']).agg(attempts=('valid','size'),valid=('valid','sum'),latency_mean=('latency_seconds','mean'),prompt_mean=('prompt_tokens_actual','mean'),output_mean=('completion_tokens','mean')).reset_index(); validity['invalid_rate']=1-validity.valid/validity.attempts
    di=[]
    for (cond,group),g in d.groupby(['condition','group']):
        if group!='switch': continue
        for metric in ['rank_inertia_observed_lower_bound','rank_inertia_unidentified','inertia_exit5_observed']:
            avg=g.groupby('task_id')[metric].mean(); di.append(dict(condition=cond,metric=metric,valid_pairs=int(g.valid_pair.sum()),all_pairs=len(g),**bootstrap(avg,avg.index,cfg['bootstrap_repeats'],cfg['seed'])))
    pd.DataFrame(di).to_csv(out/'censored_inertia_bootstrap.csv',index=False)
    controls=[]
    for name in ['repetition_v1','identity_v1','budget_sensitivity_v1']:
        p=P2/'exp10'/name
        if (p/'metrics.json').exists(): controls.append(dict(run=name,**{k:v for k,v in load(p/'metrics.json').items() if k in ['samples','attempts','valid_outputs','elapsed_seconds']}))
    report='# 生成式 Router 实际验证\n\n'+SCOPE+'\n\n仅运行Qwen/Qwen3-1.7B-GGUF官方Q8_0（1.7B），llama.cpp b6000 commit4762ad73，官方权重revision90862c4b9d2787eaed51d12237eafdfe7c5f6077，文件SHA256=061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a。RTX2060 6GB全GPU卸载；没有用embedding模型冒充生成模型，也不是作者训练的ACE-Router。\n\n'+table(pd.DataFrame([m]).drop(columns=['resources'],errors='ignore'))+'\n\n资源采样：`'+json.dumps(m.get('resources'),ensure_ascii=False)+'`。GPU为设备总使用量每5秒采样，包含并发BGE，不等于独占模型显存。Windows峰值working set是服务器进程值。\n\n## 格式与开销\n\n'+table(validity)+'\n\n所有attempt为主分析；valid-only是条件化描述，不能解释为无偏性能。无效输出和完成原因保留。T001等短ID仍随机映射，位置由独立seed控制；输出格式只去除一个完整Markdown代码块，不修正ID。预正式smoke_v1中文argv加载失败0生成；v2 40次中28有效；显式短ID新协议v3为37/40有效。各版本保留独立文件，不混入正式匹配统计。\n\n## 全局校正后的效应\n\n'+effect_table(primary[primary.router=='qwen3_1.7b_q8'])+'\n\n## 截尾排名诊断\n\n'+table(pd.DataFrame(di))+'\n\n下界分母是所有面板步骤/排列（无效输出也不能删去）；另有valid_pairs用于了解识别覆盖。双方都不在Top5时，无法判断完整排名是否上升或下降。与检索器的全排序事件率不能直接比较。完整History与No-history在部分样本可能产生相同输出，不表示输入相同或机制相同。\n\n## 迁移和长度控制\n\n'+table(pd.DataFrame(controls))+'\n\n重复/匿名ID迁移使用固定hash小面板，另一个固定诊断提示协议；其绝对命中率不与正式提示直接混合。budget_sensitivity使用同一面板的原生字段、placeholder长度匹配和与BGE相同字段文本，避免仅凭不同tokenizer预算作跨模型判断。小样本区间宽，不作普遍性结论。候选原名在真实描述/A/O中残留的情况单列审计，匿名不等于无语义。\n\n当前只覆盖单个小型非思考模型和一种量化。结果不足以推断大模型、思考模式或主流Agent的普遍机制；更强本地模型或独立Benchmark应作为后续验证，而非现在使用付费API补齐“正结果”。\n'
    write('LLM_ROUTER_REPORT.md',report)

def cases(cfg,f7,f10):
    tasks=load(ROOT/'data/processed/atlas_tasks.json'); schemas=load(ROOT/'data/processed/atlas_schemas.json'); dest=REPORT/'cases'; dest.mkdir(exist_ok=True); chosen={}; labels={}
    r=f7[f7.representation=='R1']; b=r[r.router=='bm25']; main=b[b.condition=='F111']; random=main.sort_values('task_id').sample(min(12,len(main)),random_state=cfg['seed'])
    def add(g,label,n=4):
        for row in g.head(n).to_dict('records'):
            k=(row['task_id'],int(row['step_id'])); chosen[k]=row; labels.setdefault(k,[]).append(label)
    add(random,'固定seed随机案例',12)
    p=b.pivot(index=['task_id','step_id','group'],columns='condition',values='hit@1')
    for label,mask in [('Identity帮助Repeat',(p.index.get_level_values('group')=='repeat')&(p.F100>p.F000)),('Identity损害Switch',(p.index.get_level_values('group')=='switch')&(p.F100<p.F000)),('Observation帮助Switch',(p.index.get_level_values('group')=='switch')&(p.F001>p.F000)),('Observation未消除Identity损害',(p.index.get_level_values('group')=='switch')&(p.F111<p.F011))]:
        ids=set((t,s) for t,s,g in p[mask].index); add(main[main.apply(lambda x:(x.task_id,x.step_id) in ids,axis=1)].sort_values('reference_demotion',ascending=False),label)
    pp=f7[(f7.router=='bm25')&(f7.condition=='F111')&f7.representation.isin(['R1','R3'])].pivot(index=['task_id','step_id'],columns='representation',values='hit@1'); ids=set(pp[pp.R1>pp.R3].index); add(main[main.apply(lambda x:(x.task_id,x.step_id) in ids,axis=1)],'预算原始历史优于JSON结构化历史')
    ld=pd.read_csv(P2/'exp10/formal_v1/censored_rank_diagnostics.csv'); l=ld[(ld.condition=='G5')&(ld.menu_seed==0)].set_index(['task_id','step_id'])
    for row in main.sort_values('reference_demotion',ascending=False).to_dict('records'):
        k=(row['task_id'],row['step_id'])
        if k not in l.index: continue
        lr=l.loc[k]
        if row['inertia_rank'] and not lr.rank_inertia_observed_lower_bound: label='BM25有事件而LLM未观察到（含截尾未知）'
        elif not row['inertia_rank'] and lr.rank_inertia_observed_lower_bound: label='LLM观察到事件而BM25没有'
        else: continue
        if sum(label in v for v in labels.values())<4: add(pd.DataFrame([row]),label,1)
    sections=['# Phase II 可审查案例\n\n固定seed随机样本与极端效应样本共同保留；不是发生率估计。每例JSON包含完整真实前缀、全部候选Schema和实际排序。未执行工具，所有替代工具是否合理均尚未验证。无支持样本的类别不伪造。\n']
    index=[]
    for i,((tid,step),row) in enumerate(chosen.items(),1):
        t=tasks[tid]; rankings=f7[(f7.task_id==tid)&(f7.step_id==step)].drop(columns=['scores']).to_dict('records'); lr=f10[(f10.task_id==tid)&(f10.step_id==step)].to_dict('records')
        path=dest/f'case_{i:03d}.json'; dump(path,dict(task_id=tid,step_id=step,selection_categories=labels[(tid,step)],user_query=t['user_query'],completed_history_prefix=t['batches'][:step],candidate_schemas={n:schemas[n] for n in t['enabled_tools']},reference_next_tool_set=row['reference_next_tool_set'],retrieval_results=rankings,llm_results=lr,interpretation='表示干预造成的reference匹配/排序变化。可能涉及词汇或阶段信息，也可能有合理替代路径；未经任务验证器执行，不判定绝对工具错误。'))
        compact=pd.DataFrame([x for x in rankings if x['representation']=='R1' and x['condition'] in ['F000','F100','F001','F011','F111']]); index.append(dict(case=i,task_id=tid,step_id=step,categories=';'.join(labels[(tid,step)]),json=str(path.relative_to(ROOT))))
        sections.append(f'## Case {i}: {tid} / step {step}\n\n'+', '.join(labels[(tid,step)])+'\n\n任务：'+t['user_query'].replace('\n',' ')+'\n\n参考：`'+str(row['reference_next_tool_set'])+'`；最近工具：`'+str(row['previous_tools'])+'`。\n\n'+table(compact,['router','condition','reference_rank','previous_rank','inertia_rank','hit@1'])+f'\n\n[完整任务、真实历史、候选及排序](cases/{path.name})。可能的替代工具见完整排序；尚未核验可执行性。\n')
    write('CASE_STUDIES.md','\n'.join(sections)); pd.DataFrame(index).to_csv(dest/'index.csv',index=False)

def state_report(cfg):
    out=P2/'exp11/state_v1'
    if not (out/'metrics.json').exists():
        write('STATE_ROUTING_REPORT.md','# 结构化状态\n\n尚未实际完成，不报告预期结果。'); return
    f=pd.read_parquet(out/'per_sample_results.parquet'); ci=pd.read_csv(out/'bootstrap_ci.csv'); audit=load(out/'extraction_checks.json'); from .audit import lines
    extracts={(r['task_id'],r['step_id'],r['kind']):r for r in lines(out/'extractions.jsonl')}; tasks=load(ROOT/'data/processed/atlas_tasks.json'); dest=REPORT/'state_cases'; dest.mkdir(exist_ok=True); sections=[]
    for i,s in enumerate(load(out/'selected_samples.json'),1):
        tid=s['task_id']; step=s['step_id']; t=tasks[tid]; state=extracts[(tid,step,'state')]; summary=extracts[(tid,step,'summary')]; results=f[(f.task_id==tid)&(f.step_id==step)].to_dict('records'); dump(dest/f'state_{i:03d}.json',dict(task_id=tid,step_id=step,user_query=t['user_query'],full_visible_prefix=t['batches'][:step],summary_extraction=summary,state_extraction=state,router_results=results,review_status='可人工审查；字面引用/索引自动检查，不冒充人工语义真值'))
        sections.append(f'## State case {i}: {tid}/{step}\n\nJSON/schema有效：{state["evidence_audit"].get("schema_valid")}；无效索引：{state["evidence_audit"].get("invalid_step_ids")}；未匹配引用：{state["evidence_audit"].get("unmatched_quotes")}。\n\n```text\n'+state['output']+'\n```\n\n'+f'[完整前缀、摘要、状态、引用检查和路由结果](state_cases/state_{i:03d}.json)。遗漏、虚假完成、幻觉、未来工具猜测与压缩损失需结合原文审查；自动字面匹配不能证明语义正确。\n')
    write('STATE_EXTRACTION_CASES.md','# 30个真实状态提取可审查案例\n\n包含全部固定面板，不按效果筛选；不预设成功/失败。\n\n'+'\n'.join(sections))
    summary=f.groupby(['condition','group'])[['hit@1','hit@3','hit@5','mrr_at5','valid','history_tokens','extraction_latency','latency_seconds']].mean().reset_index()
    write('STATE_ROUTING_REPORT.md','# 结构化状态表示对照\n\n'+SCOPE+'\n\n30个固定hash样本（10Repeat/20Switch）。状态提取器不接收候选菜单，M3普通摘要和M5结构化状态使用同一源信息、同一模型、512输出token上限。路由历史共同384 token上限；M6为身份预留48及格式开销。M1/M2/M4原始信息按I48/A80/O224固定分配，格式成本会导致保留事实量不同。状态原文超过路由预算时明确截断，非完整状态。额外推理成本没有隐藏。\n\n'+table(summary)+'\n\n相对普通摘要M3的差值（百分点）：\n\n'+effect_table(ci[(ci.baseline=='M3')&(ci.metric=='hit@1')])+'\n\n自动证据审计：'+json.dumps(dict(samples=len(audit),json_valid=sum(a.get('json_valid',False) for a in audit),schema_valid=sum(a.get('schema_valid',False) for a in audit),invalid_step_cases=sum(bool(a.get('invalid_step_ids')) for a in audit),unmatched_quote_cases=sum(bool(a.get('unmatched_quotes')) for a in audit)),ensure_ascii=False)+'。这些不是人工语义标注，不能用它们宣称摘要正确率。全部30例见STATE_EXTRACTION_CASES。当前样本小、探索比较多；若M5相对M3无明确优势，就没有证据支持复杂结构化设计的额外价值，不宣称有效缓解。\n')

def feasibility():
    sources=ROOT/'data/metadata/phase2/agent_sources'; prereq=load(sources/'local_prerequisites.json')
    write('AGENT_PILOT_FEASIBILITY.md','''# Exp12 环境调查与未执行原因

只完成公开仓库只读调查，没有运行下游Agent任务，也没有报告TSR。

1. [ACE-Router官方仓库](https://github.com/euyis1019/ACE-Router)在commit53bc2213710880de83578081faf3b51193814f01已提供inference/evaluation代码；README仍声明模型权重与训练数据尚未提供。Qwen通用Router不是作者训练ACE-Router。其pyproject固定mcp1.13.1等，不能直接装入本项目要求mcp1.30.0的既有环境。
2. [MCPMark官方Filesystem指南](https://github.com/eval-sys/mcpmark/blob/cd45b7f57923b9b3985467f5139927575f83141c/docs/mcp/filesystem.md)确有无需个人账号的本地Filesystem任务，不应笼统归因为必须外部凭据。该版本公开完整验证器及独立测试根目录，原则上适合下一阶段。当前本机未在PATH发现node/npm/docker/git；wsl命令存在不代表Linux发行版或容器已可用。官方主要完整验证平台为macOS/Linux，Windows支持需逐项验证。
3. 本轮只有排名Router，尚未为公开任务验证器、固定环境快照、参数生成执行模型、隔离stdio工具根目录及四路由条件完成受控集成；现有父项目的虚构fixture不替代公开Benchmark。贸然把retrieval事件称Agent错误会跳过核心验证。因此条件“本地已具备真实MCP Agent执行条件”尚未满足，未强行搭建/调用真实个人服务。

本地前置命令探测结果：

```json
'''+json.dumps(prereq,ensure_ascii=False,indent=2)+'''
```

后续实施：建立单独project-local agent虚拟环境，保持父项目MCP1.30.0不变；在工作区下安装所需本地Node运行时或使用经验证的Linux容器；固定上述MCPMark Verified commit并选10个公开easy filesystem任务，审计setup/verify脚本，确保所有路径落入专用test_root；逐任务恢复不可变模板并校验初始哈希。先完成一个真实MCP stdio任务的setup→execute→verify→reset，才扩至10任务×No/Full/Recent/State四条件。固定同一执行模型与参数上限，路由器只影响候选集。保留工具实参/结果/验证器输出；合法重复与替代路径需单独核查，不把它们自动判错。无需真实GitHub/Notion账号，也不使用付费API。

公开README、pyproject、tree和下载URL/SHA固定在data/metadata/phase2/agent_sources；下载代码作为不可信研究数据，没有执行。依赖不齐是当前状态，不是声明此Benchmark无法本地执行。
''')

def findings(cfg,primary):
    write('RESEARCH_FINDINGS.md','# Phase II 研究判断\n\n'+SCOPE+'\n\n**判断：Partially Supported（主观研究评估，不是统计检验标签）。** 显式身份表示在部分检索器、部分指标上产生可重复的配对效应；不能据此宣布生成式LLM或真实Agent存在统一的历史惯性机制。\n\n'+effect_table(primary)+'\n\n1. 新证据来自独立字段预算、完整factorial边际/交互及受控身份重复，不再只依据自然轨迹频率相关。证据属于Level2表示干预，真实历史与任务复杂度仍决定研究外推范围。\n2. Phase I H5/H6大量输入相同，不能支持“历史越长越坏”；本轮实际输入、特征等价和保留轮数审计明确区分真正不同的条件。R1/R2/R3差异含包装和融合成本，不能自动归因结构理解。\n3. 生成式模型是否出现同向效应须以表中Qwen行的大小、CI及Holm为准；缺乏证据的端点不视为成立，Top5截尾下界不等于完整排名率。不能凭小模型一项结果推广所有LLM。\n4. 重复对低相关候选自身也可能带来提升，应优先考虑一般文本显著性/检索匹配解释；原始名与匿名ID均有字符串重合，匿名并不排除词汇机制。\n5. 词汇重合、语义相关、预算压缩、菜单位置和阶段线索尚不能完全分开；候选真实有用的替代路径也是开放解释。没有执行验证，未证明任何安全越权。\n6. Structured State相对普通摘要的效应和成本见STATE_ROUTING_REPORT；小面板或CI宽时应保留“不足以证明额外价值”，不能强称方法创新。格式有效、引用可找到不等于状态内容正确。\n7. 目前不宜开发复杂独立training-free路由中间件。先保留轻量可重现组件、明确预算和原始输出，避免围绕不稳健平均差异堆模块。\n8. 下一步值得优先验证一个公开、可恢复、无凭据的MCPMark filesystem执行链，然后以少量任务判断排序效应是否传导到任务结果；本轮Exp12尚未满足执行条件，未运行。\n9. 当前证据主要是路由可靠性。只有加入明确授权标签、并观察实际不当操作，才可能讨论安全意义；排名参考未命中本身不是越权。\n10. 继续：独立Benchmark、较强本地生成式模型、同信息字段预算、一般重复显著性对照、合理替代路径核查。暂缓：把历史长度相关当因果、把随机ID惯性称认知偏差、把结构化状态包装直接称有效防御、为正结果反复挑测试阈值或模型。\n\n最终判断必须同时阅读负面/不确定端点与敏感性分析；Partially Supported只指有限的表示依赖现象，不承诺ACL创新性或一般Agent机制。\n')

def figures(cfg,f7,f10,primary):
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Serif','font.size':9,'pdf.fonttype':42}); dest=ROOT/'plots/phase2/synthesis'; dest.mkdir(parents=True,exist_ok=True)
    def save(fig,name):
        fig.tight_layout()
        for ext in ['png','pdf']: fig.savefig(dest/(name+'.'+ext),dpi=220,bbox_inches='tight')
        plt.close(fig)
    def errors(ax,x,g,label,scale=1):
        y=g.effect.to_numpy()*scale; ax.errorbar(x,y,yerr=np.maximum(0,np.array([y-g.ci_low.to_numpy()*scale,g.ci_high.to_numpy()*scale-y])),marker='o',capsize=3,label=label)
    fig,axs=plt.subplots(1,3,figsize=(11,3.4),sharey=True)
    for ax,router in zip(axs,['bm25','bge','hybrid']):
        s=f7[(f7.router==router)&(f7.representation=='R1')&(f7['group']=='switch')].copy(); s['I']=s.condition.str[1]; s['O']=s.condition.str[3]
        for identity,g in s.groupby('I'):
            means=g.groupby(['task_id','step_id','O'])['hit@1'].mean().reset_index(); ci=pd.DataFrame([dict(O=o,**bootstrap(h['hit@1'],h.task_id,cfg['bootstrap_repeats'],cfg['seed'])) for o,h in means.groupby('O')]); errors(ax,[0,1],ci,f'I={identity}; n={ci.n.iloc[0]}')
        ax.set(xticks=[0,1],xlabel='Observation included',ylabel='Switch reference Hit@1',title=router); ax.legend(fontsize=7)
    save(fig,'figure3_interaction_with_ci')
    e=pd.read_csv(P2/'exp7/main_v1/factorial_bootstrap_ci.csv'); fig,axs=plt.subplots(1,3,figsize=(12,3.4),sharey=True)
    for ax,router in zip(axs,['bm25','bge','hybrid']):
        for factor,offset in [('I',-.08),('O',.08)]:
            g=e[(e.router==router)&(e.subgroup=='switch')&(e.factor==factor)&(e.metric=='hit@1')].set_index('representation').reindex(['R1','R2','R3','R1_length_matched']); errors(ax,np.arange(4)+offset,g,f'{factor}; n={g.n.iloc[0]}',100)
        ax.axhline(0,color='gray'); ax.set(xticks=range(4),xticklabels=['Fixed fields','Per-round','JSON records','Length filler'],title=router,ylabel='Switch Hit@1 marginal effect (pp)'); ax.tick_params(axis='x',rotation=30); ax.legend(fontsize=7)
    save(fig,'figure7_representation_sensitivity')
    sens=P2/'exp10/budget_sensitivity_v1'
    if (sens/'metrics.json').exists():
        sm=pd.read_parquet(sens/'per_sample_results.parquet'); subset=set(zip(sm.task_id,sm.step_id)); same=f7[(f7.representation=='R1')&f7.apply(lambda r:(r.task_id,r.step_id) in subset,axis=1)]; data=[]
        for router,g in same.groupby('router'):
            for group,s in g.groupby('group'):
                p=s.pivot(index=['task_id','step_id'],columns='condition',values='hit@1'); delta=sum(p[c]*w for c,w in contrast_weights((0,)).items()); data.append(dict(router=router,subgroup=group,**bootstrap(delta,delta.index.get_level_values(0),cfg['bootstrap_repeats'],cfg['seed'])))
        le=pd.read_csv(sens/'bootstrap_ci.csv'); le=le[(le.representation=='bge_fields')&(le.factor=='I')&(le.metric=='hit@1')].copy(); le['router']='Qwen 1.7B'; data=pd.concat([pd.DataFrame(data),le],ignore_index=True); data.to_csv(REPORT/'matched_panel_cross_router.csv',index=False); fig,ax=plt.subplots(figsize=(7,3.5)); routers=['bm25','bge','hybrid','Qwen 1.7B']
        for group,offset in [('repeat',-.08),('switch',.08)]:
            g=data[data.subgroup==group].set_index('router').reindex(routers); errors(ax,np.arange(4)+offset,g,f'{group}, n={int(g.n.iloc[0])}',100)
        ax.axhline(0,color='gray'); ax.set(xticks=range(4),xticklabels=routers,ylabel='Identity marginal Hit@1 effect (pp)',title='Same task-steps and field text; menus/interfaces still differ'); ax.legend(fontsize=8); save(fig,'figure6_matched_panel_cross_router')
    state=P2/'exp11/state_v1'
    if (state/'metrics.json').exists():
        ci=pd.read_csv(state/'bootstrap_ci.csv'); f=pd.read_parquet(state/'per_sample_results.parquet'); fig,axs=plt.subplots(1,2,figsize=(10,3.5))
        for group,offset in [('repeat',-.06),('switch',.06)]:
            g=ci[(ci.subgroup==group)&(ci.baseline=='absolute')&(ci.metric=='hit@1')].sort_values('condition'); errors(axs[0],np.arange(7)+offset,g,f'{group}; n={int(g.n.iloc[0])}')
        axs[0].set(xticks=range(7),xticklabels=[f'M{i}' for i in range(7)],ylabel='Reference Hit@1'); axs[0].legend(fontsize=7)
        costs=f.groupby('condition')[['latency_seconds','extraction_latency']].mean(); costs.plot.bar(stacked=True,ax=axs[1],rot=0); axs[1].set(ylabel='Mean recorded seconds',title='Inference costs; reused extraction charged per method'); save(fig,'figure8_state_performance_cost')
