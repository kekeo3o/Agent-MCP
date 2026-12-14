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

def review_dump(path,value):
    def plain(x):
        if isinstance(x,np.ndarray): return plain(x.tolist())
        if isinstance(x,np.generic): return plain(x.item())
        if isinstance(x,float) and not np.isfinite(x): return None
        if isinstance(x,dict): return {k:plain(v) for k,v in x.items()}
        if isinstance(x,(list,tuple)): return [plain(v) for v in x]
        return x
    dump(path,plain(value))

def effect_table(f):
    f=f.copy()
    for c in ['effect','ci_low','ci_high']: f[c]=f[c]*100
    cols=[x for x in ['description_cohort','router','representation','subgroup','factor','metric','condition','baseline','pair','contrast','effect','ci_low','ci_high','n','n_tasks','p_holm'] if x in f]
    return table(f,cols)

SCOPE='''本轮是同一公开 Benchmark 上的内部机制探索。Phase I 结果已经用于提出假设；本轮不构成独立确认。下一步参考工具仅代表一条已知可行路径。本文的命中、损害、惯性均为 reference-tool matching / 排名诊断，不是绝对工具正确性、实际执行失败或安全越权。

置信区间采用 seed=0 的 2000 次 task-level paired bootstrap，同任务全部步骤作为一个重采样簇，估计量为步骤加权平均。菜单/ID随机种子先在步骤内求平均。p值为中心化簇bootstrap的近似零假设尾概率，不是精确置换检验。主要比较预先固定；全局主表将 BM25、BGE 与 Qwen 的七个端点合并为21项 Holm 家族，由前两者融合而来的 Hybrid 单列7项家族；Holm不要求跨方法统计独立，本轮也不将同源数据视为独立复现。大量其余比较均为探索性，不能从某一条未校正显著结果推出普遍规律。'''

def generate(cfg):
    out7=P2/'exp7/main_v1'; out8=P2/'exp8/main_v1'; out9=P2/'exp9/main_v1'; out10=P2/'exp10/formal_v1'; out11=P2/'exp11/state_v1'
    required=[p/'metrics.json' for p in [out7,out8,out9,out10]]
    if not all(p.exists() for p in required): raise RuntimeError('Formal real results must exist before final reports')
    from .llm_output_audit import run as output_audit
    output_audit(cfg)
    from .identity_pairs import run as identity_pair_audit
    identity_pair_audit(cfg)
    from .subgroups import run as subgroup_audit
    subgroup_audit(cfg)
    from .publish_audit import run as publish_actual_audit
    publish_actual_audit(cfg)
    from .description_quality import run as description_quality_audit
    description_quality_audit(cfg)
    if (P2/'exp7/atomic_identity_v1/metrics.json').exists():
        from .atomic_analysis import run as atomic_audit
        atomic_audit(cfg)
        clipped=load(REPORT/'audits/structured_identity_completeness.json'); atomic=load(REPORT/'audits/atomic_identity_validation.json'); atomic_effects=pd.read_csv(REPORT/'audits/atomic_identity_effects.csv')
        write('REPRESENTATION_AUDIT_AMENDMENT.md','# 结构化身份预算审计与显式补充条件\n\n原R3的JSON行均可解析，但'+str(clipped['samples_with_incomplete_name'])+'/'+str(clipped['samples'])+'步骤含被截短的身份值；格式有效不代表身份完整。所有原结果保留，不能单靠原R3效应减弱证明结构化方法有效。\n\n补充条件R3_atomic仅以原子方式保留完整名称，预算I48/A64/O160不变，所有1616步的A/O hash与原R3逐一一致；不按结果筛选样本。保存于exp7/atomic_identity_v1，属于发现输入问题之后的探索性补充，不替换预设主结果。\n\n'+table(pd.DataFrame([atomic]))+'\n\n'+effect_table(atomic_effects[(atomic_effects.factor=='I')&(atomic_effects.metric=='hit@1')&(atomic_effects.contrast=='effect')])+'\n\n该预算基本只容纳最近一个完整名称（1617记录/1616步骤），所以相对R1同时改变可见身份数量/新近性，不能称纯JSON格式效应。Switch CI跨零，不能将其宣称为普遍有效缓解；Repeat仍有收益。主R1 Identity工具名称始终按完整原子保留，正式LLM同样采用原子名称规则，因此原R3片段问题没有污染主结果。\n')
    e=pd.read_csv(out7/'factorial_bootstrap_ci.csv'); llm=pd.read_csv(out10/'factorial_effects.csv'); llm['representation']='LLM_native'; primary=pd.concat([e[e.primary],llm[llm.primary]],ignore_index=True); primary['family']=np.where(primary.router=='hybrid','dependent_hybrid7','base_routers21'); primary=holm(primary.drop(columns=['p_holm'],errors='ignore')); primary.to_csv(REPORT/'primary_endpoints_global_holm.csv',index=False)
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
    exp=exp.replace('411个完整工具 Schema 任务','411个Schema-name匹配任务（其中296个任务的全部候选具有非空自然语言描述，115个任务含null/空描述工具；主结果使用真实可用字段，不能称所有工具的描述均完整）')
    write('EXPERIMENT_REPORT.md',exp)
    quality=pd.read_csv(REPORT/'audits/description_quality_effects.csv'); coverage=load(REPORT/'audits/description_completeness.json')
    write('DATA_QUALITY_SUPPLEMENT.md','# Schema匹配与自然语言描述完整性\n\n官方历史catalog共307工具，其中13项description为null/空；完整Schema-name匹配的411任务实际使用其中5项，涉及115任务。296任务所有候选具有非空自然语言description。参数Schema/name是真实来源，null不被补写成虚构描述；“Schema匹配”仅表示真实目录存在对应定义，不等于自然语言描述非空。L3描述视图只使用实际非空内容，缺失时为空，其信息量及有效条件等价必须单独判断。\n\n'+json.dumps(coverage,ensure_ascii=False,indent=2)+'\n\n## 明确分开的数据质量子集\n\n'+effect_table(quality[(quality.description_cohort!='all_available_fields_mixed')&(quality.factor=='I')&(quality.metric=='hit@1')&quality.subgroup.isin(['repeat','switch'])])+'\n\n上表description_cohort完整名称见audits/description_quality_effects.csv（此表保留在原CSV列中）；all_nonempty_descriptions为全部候选自然语言描述非空的296任务子集，contains_null_or_blank_descriptions为115任务。这里是数据缺陷发现后的客观可用性敏感性，不替换原411主样本、不改原标签或删除不利结果。\n\n## 生成式跨Server分组\n\n'+table(quality[(quality.router=='qwen3_1.7b_q8')&(quality.factor=='I')&(quality.subgroup=='switch_across_servers')],['description_cohort','metric','effect','ci_low','ci_high','n','n_tasks'])+'\n\n该表效应为原始比例（乘100为百分点）。完整描述子集的CI跨零不能自动证明缺失描述造成损害，因为任务域、阶段、样本量随子集一起变化。这进一步限制了将生成式探索信号称普遍机制的合理性。主21端点仍基于所有实际可用字段的原始面板；补充分组不构成独立验证。\n')
    mechanism(cfg,e,primary,sensitivity,repeated,identity)
    cohorts=pd.read_csv(REPORT/'audits/server_revisit_effects.csv'); within_task=pd.read_csv(REPORT/'audits/server_heterogeneity_within_task.csv'); ranks=pd.read_csv(REPORT/'audits/identity_specific_rank_bootstrap.csv')
    write('SERVER_SWITCH_ANALYSIS.md','# Server切换异质性：最值得进一步验证的线索\n\n'+SCOPE+'\n\n## 主表示与生成式面板\n\n'+effect_table(cohorts[(cohorts.representation.isin(['R1','LLM_native']))&(cohorts.factor=='I')&(cohorts.metric=='hit@1')])+'\n\n以上是预定义cohort的探索性分析，未加入主21端点家族，不以未校正的某项CI宣称一般规律。跨Server、同Server的步骤位置、工具语义和历史内容并不相同。Revisit数量少、CI宽，保留而不强化解释。\n\n## 控制任务、原始Q、候选菜单与Schema的对照\n\n'+effect_table(within_task)+'\n\n此表先在每个task内分别平均同Server/跨Server步骤的I边际效应，再作差；只包含同时有两类步骤的348个任务，任务等权，区别于主表的步骤加权估计量。原始任务、候选数量与工具文档在同task中固定，但步位、函数、状态和历史长度仍不同，不能称Server切换的因果效应。\n\n## 表示敏感性\n\n'+effect_table(cohorts[(cohorts.router=='bge')&(cohorts.factor=='I')&(cohorts.metric=='hit@1')&cohorts.subgroup.isin(['switch_same_server','switch_across_servers'])])+'\n\n总体BGE损害在某些表示下接近零，并不等于所有场景都消失；同Server收益和跨Server损害可能相互抵消。跨五种表示仍出现同向跨Server负效应，是有限数据上的一致性；表示共享任务，不是五次独立复现。名称自带Server前缀、功能相似性、阶段内容与命名约定尚不能区分。后续应固定可见身份记录集合，分开Server前缀/函数后缀及匿名ID，并在独立Benchmark/较强本地模型验证，而非直接命名新认知机制。原始O并不等于结构化Task State，O的分组效应另保存在server_revisit_effects.csv。\n\n## 身份因素专属的排名事件\n\n'+effect_table(ranks[(ranks.representation=='R1')&(ranks.subgroup=='switch')&ranks.metric.isin(['identity_inertia_event','identity_inertia_exit@5'])])+'\n\n这些事件分别比较F100−F000、F110−F010、F101−F001、F111−F011，严格保持同一A/O；先在每步四种AO背景中平均，再task bootstrap。因此是对四种诊断背景均匀平均的事件率，不是独立样本翻四倍，也不是自然执行中独特失败步骤的比例。LLM版本在formal_v1/identity_specific_censored_bootstrap.csv，只能观察Top5下界；不得与完整排序率直接等同。\n')
    llm_report(cfg,f10,primary)
    from .transfer_analysis import run as transfer_audit
    transfer_audit(cfg)
    case_f7=pd.concat([f7,pd.read_parquet(P2/'exp7/atomic_identity_v1/per_sample_results.parquet')],ignore_index=True) if (P2/'exp7/atomic_identity_v1/per_sample_results.parquet').exists() else f7
    cases(cfg,case_f7,f10)
    state_report(cfg)
    if (out11/'metrics.json').exists():
        from .state_diagnosis import run as diagnose_state
        diagnose_state()
        for name in ['STATE_ROUTING_REPORT.md','EXPERIMENT_REPORT.md']:
            p=REPORT/name; p.write_text(p.read_text(encoding='utf-8')+'\n\n状态输出契约诊断：30例中12例为可解析JSON，仅2例符合预设7数组契约；17例触及512输出token上限，10例可解析JSON只缺顶层evidence_step_ids。这些失败不等于事实语义均错误。严格pipeline与原始路由分数均保留；不能把格式门槛造成的差异误当状态表示理论已被否定。见[状态格式诊断](STATE_FORMAT_DIAGNOSIS.md)；未调高预算重跑或事后修复输出。\n',encoding='utf-8')
    feasibility()
    findings(cfg,primary)
    p=REPORT/'RESEARCH_FINDINGS.md'; p.write_text(p.read_text(encoding='utf-8')+'\n\n状态表示在当前30例设置下没有证明超过普通摘要的额外价值。严格格式只通过2/30，但其中10个JSON仅缺顶层证据索引，17个输出达到长度上限；因此失败包含输出契约与预算瓶颈，不能据此否定一般Task State思路。未改提示/预算重跑以追求正结果。原始M5−M3的Switch Hit@1为+10pp、95%CI约[−10,+30]，证据很宽；严格pipeline差异另报。下一步先解决可测量的契约可用性，再在新数据上比较强摘要baseline。\n\n小规模LLM重复/匿名ID、恢复缓存和实际长度偏差详见[迁移对照](TRANSFER_CONTROL_REPORT.md)。8例重复面板Hit@1全为0，存在地板效应；不能凭它声称没有额外损害。\n',encoding='utf-8')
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
    control_names=[next((mode+'_'+v for v in ['v2','v1'] if (P2/'exp10'/(mode+'_'+v)/'metrics.json').exists()),mode+'_v1') for mode in ['repetition','identity']]+['budget_sensitivity_v1']
    for name in control_names:
        p=P2/'exp10'/name
        if (p/'metrics.json').exists(): controls.append(dict(run=name,**{k:v for k,v in load(p/'metrics.json').items() if k in ['samples','attempts','valid_outputs','elapsed_seconds']}))
    report='# 生成式 Router 实际验证\n\n'+SCOPE+'\n\n仅运行Qwen/Qwen3-1.7B-GGUF官方Q8_0（1.7B），llama.cpp b6000 commit4762ad73，官方权重revision90862c4b9d2787eaed51d12237eafdfe7c5f6077，文件SHA256=061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a。RTX2060 6GB全GPU卸载；没有用embedding模型冒充生成模型，也不是作者训练的ACE-Router。\n\n'+table(pd.DataFrame([m]).drop(columns=['resources'],errors='ignore'))+'\n\n资源采样：`'+json.dumps(m.get('resources'),ensure_ascii=False)+'`。GPU为设备总使用量每5秒采样，包含并发BGE，不等于独占模型显存。Windows峰值working set是服务器进程值。\n\n## 格式与开销\n\n'+table(validity)+'\n\n所有attempt为主分析；valid-only是条件化描述，不能解释为无偏性能。无效输出和完成原因保留。T001等短ID仍随机映射，位置由独立seed控制；输出格式只去除一个完整Markdown代码块，不修正ID。预正式smoke_v1中文argv加载失败0生成；v2 40次中28有效；显式短ID新协议v3为37/40有效。各版本保留独立文件，不混入正式匹配统计。\n\n## 全局校正后的效应\n\n'+effect_table(primary[primary.router=='qwen3_1.7b_q8'])+'\n\n## 截尾排名诊断\n\n'+table(pd.DataFrame(di))+'\n\n下界分母是所有面板步骤/排列（无效输出也不能删去）；另有valid_pairs用于了解识别覆盖。双方都不在Top5时，无法判断完整排名是否上升或下降。与检索器的全排序事件率不能直接比较。完整History与No-history在部分样本可能产生相同输出，不表示输入相同或机制相同。\n\n## 迁移和长度控制\n\n'+table(pd.DataFrame(controls))+'\n\n重复/匿名ID迁移使用固定hash小面板，另一个固定诊断提示协议；其绝对命中率不与正式提示直接混合。budget_sensitivity使用同一面板的原生字段、placeholder长度匹配和与BGE相同字段文本，避免仅凭不同tokenizer预算作跨模型判断。小样本区间宽，不作普遍性结论。候选原名在真实描述/A/O中残留的情况单列审计，匿名不等于无语义。\n\n当前只覆盖单个小型非思考模型和一种量化。结果不足以推断大模型、思考模式或主流Agent的普遍机制；更强本地模型或独立Benchmark应作为后续验证，而非现在使用付费API补齐“正结果”。\n'
    write('LLM_ROUTER_REPORT.md',report)
    reasons=f.explode('invalid_reasons').dropna(subset=['invalid_reasons']).groupby(['condition','group','invalid_reasons']).size().rename('attempts_with_reason').reset_index(); reasons.to_csv(out/'invalid_reason_counts.csv',index=False)
    fresh=f[(~f.cache_hit.astype(bool))&(f.latency_seconds>0)].copy(); fresh['request_output_tokens_per_second']=fresh.completion_tokens/fresh.latency_seconds
    throughput=dict(fresh_requests=len(fresh),cached_conditions=int(f.cache_hit.sum()),request_latency_median_seconds=float(fresh.latency_seconds.median()),request_latency_p95_seconds=float(fresh.latency_seconds.quantile(.95)),output_tokens_per_request_mean=float(fresh.completion_tokens.mean()),output_tokens_per_second_request_median=float(fresh.request_output_tokens_per_second.median()),definition='Output tokens / full request latency, includes prompt prefill and HTTP overhead; not pure decoder TPS')
    dump(out/'throughput.json',throughput)
    (REPORT/'LLM_ROUTER_REPORT.md').write_text((REPORT/'LLM_ROUTER_REPORT.md').read_text(encoding='utf-8')+'\n\n## 实际吞吐与无效原因\n\n'+json.dumps(throughput,ensure_ascii=False,indent=2)+'\n\n'+table(reasons)+'\n\n同一attempt可有多个无效原因，原因计数不能直接相加为独立样本数。`inference_error`属于基础设施/上下文错误，应与模型格式能力分开。all-attempt主分数保留这些条件记录，不把它们解释为安全或已识别的偏好缺失。\n',encoding='utf-8')
    specific=pd.read_csv(out/'identity_specific_censored_bootstrap.csv'); detail=pd.read_csv(out/'identity_specific_censored_by_pair_bootstrap.csv'); p=REPORT/'LLM_ROUTER_REPORT.md'; p.write_text(p.read_text(encoding='utf-8')+'\n\n## 保持A/O不变的身份专属排名事件\n\n'+effect_table(specific[(specific.subgroup=='switch')])+'\n\n'+effect_table(detail[(detail.subgroup=='switch')&detail.metric.isin(['identity_inertia_observed_lower_bound','identity_inertia_exit5_observed'])])+'\n\n四种AO背景及两个排列先在步骤内平均。全背景平均可观察身份惯性下界为6.94%，参考退出Top5下界为3.38%；23.81%仍受Top5截尾而无法判定，另有无效配对。局部可识别排名变化确实存在；它与总体Hit主端点未获明确净损害证据并不矛盾。不是自然执行错误率，也不证明历史特有认知机制，需结合重复任意候选的对照。比例表已乘100为百分比。\n',encoding='utf-8')

def cases(cfg,f7,f10):
    tasks=load(ROOT/'data/processed/atlas_tasks.json'); schemas=load(ROOT/'data/processed/atlas_schemas.json'); dest=REPORT/'cases'; dest.mkdir(exist_ok=True); chosen={}; labels={}
    r=f7[f7.representation=='R1']; b=r[r.router=='bm25']; main=b[b.condition=='F111']; random=main.sort_values('task_id').sample(min(12,len(main)),random_state=cfg['seed'])
    def add(g,label,n=4):
        for row in g.head(n).to_dict('records'):
            k=(row['task_id'],int(row['step_id'])); chosen[k]=row; labels.setdefault(k,[]).append(label)
    add(random,'固定seed随机案例',12)
    p=b.pivot(index=['task_id','step_id','group'],columns='condition',values='hit@1')
    for label,mask in [('Identity帮助Repeat',(p.index.get_level_values('group')=='repeat')&(p.F100>p.F000)),('Identity损害Switch',(p.index.get_level_values('group')=='switch')&(p.F100<p.F000)),('Identity也可能帮助Switch：反对普遍损害',(p.index.get_level_values('group')=='switch')&(p.F100>p.F000)),('Identity损害Repeat：反例',(p.index.get_level_values('group')=='repeat')&(p.F100<p.F000)),('Observation帮助Switch',(p.index.get_level_values('group')=='switch')&(p.F001>p.F000)),('Observation损害Switch：反例',(p.index.get_level_values('group')=='switch')&(p.F001<p.F000)),('Observation未消除Identity损害',(p.index.get_level_values('group')=='switch')&(p.F111<p.F011))]:
        ids=set((t,s) for t,s,g in p[mask].index); add(main[main.apply(lambda x:(x.task_id,x.step_id) in ids,axis=1)].sort_values('reference_demotion',ascending=False),label)
    pp=f7[(f7.router=='bm25')&(f7.condition=='F111')&f7.representation.isin(['R1','R3'])].pivot(index=['task_id','step_id'],columns='representation',values='hit@1'); ids=set(pp[pp.R1>pp.R3].index); add(main[main.apply(lambda x:(x.task_id,x.step_id) in ids,axis=1)],'预算原始历史优于JSON结构化历史')
    overlapping={'wikipedia_get_article','wikipedia_get_summary','wikipedia_summarize_article_for_query','wikipedia_extract_key_facts','pubmed_search_pubmed_key_words','pubmed_search_pubmed_advanced'}
    alternatives=r[(r.router=='bge')&(r.condition=='F111')]; ids={(x.task_id,x.step_id) for x in alternatives.itertuples() if x.ranking[0] in overlapping and any(n in overlapping and n!=x.ranking[0] for n in x.reference_next_tool_set)}
    add(main[main.apply(lambda x:(x.task_id,x.step_id) in ids,axis=1)],'可能的合理替代：相同信息访问领域的工具，尚未执行核验')
    ld=pd.read_csv(P2/'exp10/formal_v1/censored_rank_diagnostics.csv'); l=ld[(ld.condition=='G5')&(ld.menu_seed==0)].set_index(['task_id','step_id'])
    for row in main.sort_values('reference_demotion',ascending=False).to_dict('records'):
        k=(row['task_id'],row['step_id'])
        if k not in l.index: continue
        lr=l.loc[k]
        if row['inertia_rank'] and lr.valid_pair and not lr.rank_inertia_observed_lower_bound and not lr.rank_inertia_unidentified: label='BM25有事件，LLM在Top5可识别范围内无事件'
        elif row['inertia_rank'] and (not lr.valid_pair or lr.rank_inertia_unidentified): label='BM25有事件，LLM截尾或无效导致无法判定'
        elif not row['inertia_rank'] and lr.rank_inertia_observed_lower_bound: label='LLM观察到事件而BM25没有'
        else: continue
        if sum(label in v for v in labels.values())<4: add(pd.DataFrame([row]),label,1)
    from .audit import lines
    actual_inputs={k:[] for k in chosen}; llm_inputs={k:[] for k in chosen}
    for run in [P2/'exp7/main_v1',P2/'exp7/atomic_identity_v1']:
        if not (run/'input_audit.jsonl').exists(): continue
        for rec in lines(run/'input_audit.jsonl'):
            k=(rec['task_id'],rec['step_id'])
            if k in actual_inputs: actual_inputs[k].append(rec)
    for rec in lines(P2/'exp10/formal_v1/llm_router_outputs.jsonl'):
        k=(rec['task_id'],rec['step_id'])
        if k in llm_inputs: llm_inputs[k].append(rec)
    sections=['# Phase II 可审查案例\n\n固定seed随机样本与极端效应样本共同保留；不是发生率估计。每例JSON包含完整真实前缀、全部候选Schema、实际排序与保存的实际输入。未执行工具，所有替代工具是否合理均尚未验证。无支持样本的类别不伪造。原R3有身份片段缺陷，补充R3_atomic完整名称结果也保留，勿把包装信息损失误称纯格式机制。\n']
    index=[]
    for i,((tid,step),row) in enumerate(chosen.items(),1):
        t=tasks[tid]; rankings=f7[(f7.task_id==tid)&(f7.step_id==step)].drop(columns=['scores']).to_dict('records'); lr=f10[(f10.task_id==tid)&(f10.step_id==step)].to_dict('records')
        path=dest/f'case_{i:03d}.json'; review_dump(path,dict(task_id=tid,step_id=step,selection_categories=labels[(tid,step)],user_query=t['user_query'],completed_history_prefix=t['batches'][:step],candidate_schemas={n:schemas[n] for n in t['enabled_tools']},reference_next_tool_set=row['reference_next_tool_set'],retrieval_results=rankings,actual_retrieval_input_audits=actual_inputs[(tid,step)],llm_results=lr,actual_llm_records=llm_inputs[(tid,step)],interpretation='表示干预造成的reference匹配/排序变化。可能涉及词汇或阶段信息，也可能有合理替代路径；未经任务验证器执行，不判定绝对工具错误。'))
        compact=pd.DataFrame([x for x in rankings if x['representation']=='R1' and x['condition'] in ['F000','F100','F001','F011','F111']]); index.append(dict(case=i,task_id=tid,step_id=step,categories=';'.join(labels[(tid,step)]),json=str(path.relative_to(ROOT))))
        sections.append(f'## Case {i}: {tid} / step {step}\n\n'+', '.join(labels[(tid,step)])+'\n\n任务：'+t['user_query'].replace('\n',' ')+'\n\n参考：`'+str(row['reference_next_tool_set'])+'`；最近工具：`'+str(row['previous_tools'])+'`。\n\n'+table(compact,['router','condition','reference_rank','previous_rank','inertia_rank','hit@1'])+f'\n\n[完整任务、真实历史、候选及排序](cases/{path.name})。可能的替代工具见完整排序；尚未核验可执行性。\n')
    write('CASE_STUDIES.md','\n'.join(sections)); pd.DataFrame(index).to_csv(dest/'index.csv',index=False)
    coverage=pd.Series([category for categories in labels.values() for category in categories]).value_counts().rename_axis('category').reset_index(name='case_count'); coverage.to_csv(dest/'category_coverage.csv',index=False)

def state_report(cfg):
    out=P2/'exp11/state_v1'
    if not (out/'metrics.json').exists():
        write('STATE_ROUTING_REPORT.md','# 结构化状态\n\n尚未实际完成，不报告预期结果。'); return
    f=pd.read_parquet(out/'per_sample_results.parquet'); ci=pd.read_csv(out/'bootstrap_ci.csv'); audit=load(out/'extraction_checks.json'); from .audit import lines
    extracts={(r['task_id'],r['step_id'],r['kind']):r for r in lines(out/'extractions.jsonl')}; tasks=load(ROOT/'data/processed/atlas_tasks.json'); dest=REPORT/'state_cases'; dest.mkdir(exist_ok=True); sections=[]
    for i,s in enumerate(load(out/'selected_samples.json'),1):
        tid=s['task_id']; step=s['step_id']; t=tasks[tid]; state=extracts[(tid,step,'state')]; summary=extracts[(tid,step,'summary')]; results=f[(f.task_id==tid)&(f.step_id==step)].to_dict('records'); review_dump(dest/f'state_{i:03d}.json',dict(task_id=tid,step_id=step,user_query=t['user_query'],full_visible_prefix=t['batches'][:step],summary_extraction=summary,state_extraction=state,router_results=results,review_status='可人工审查；字面引用/索引自动检查，不冒充人工语义真值'))
        sections.append(f'## State case {i}: {tid}/{step}\n\nJSON/schema有效：{state["evidence_audit"].get("schema_valid")}；无效索引：{state["evidence_audit"].get("invalid_step_ids")}；未匹配引用：{state["evidence_audit"].get("unmatched_quotes")}。\n\n```text\n'+state['output']+'\n```\n\n'+f'[完整前缀、摘要、状态、引用检查和路由结果](state_cases/state_{i:03d}.json)。遗漏、虚假完成、幻觉、未来工具猜测与压缩损失需结合原文审查；自动字面匹配不能证明语义正确。\n')
    write('STATE_EXTRACTION_CASES.md','# 30个真实状态提取可审查案例\n\n包含全部固定面板，不按效果筛选；不预设成功/失败。\n\n'+'\n'.join(sections))
    summary=f.groupby(['condition','group'])[['hit@1','hit@3','hit@5','mrr_at5','valid','extraction_valid','pipeline_valid','pipeline_hit@1','pipeline_hit@5','pipeline_mrr_at5','history_tokens','extraction_latency','latency_seconds']].mean().reset_index()
    write('STATE_ROUTING_REPORT.md','# 结构化状态表示对照\n\n'+SCOPE+'\n\n30个固定hash样本（10Repeat/20Switch）。状态提取器不接收候选菜单，M3普通摘要和M5结构化状态使用同一源信息、同一模型、512输出token上限。路由历史共同384 token上限；M6为身份预留48及格式开销。M1/M2/M4原始信息按I48/A80/O224固定分配，格式成本会导致保留事实量不同。状态原文超过路由预算时明确截断，非完整状态。额外推理成本没有隐藏。\n\n'+table(summary)+'\n\n相对普通摘要M3的差值（百分点）：\n\n'+effect_table(ci[(ci.baseline=='M3')&(ci.metric=='hit@1')])+'\n\n自动证据审计：'+json.dumps(dict(samples=len(audit),json_valid=sum(a.get('json_valid',False) for a in audit),schema_valid=sum(a.get('schema_valid',False) for a in audit),invalid_step_cases=sum(bool(a.get('invalid_step_ids')) for a in audit),unmatched_quote_cases=sum(bool(a.get('unmatched_quotes')) for a in audit)),ensure_ascii=False)+'。这些不是人工语义标注，不能用它们宣称摘要正确率。全部30例见STATE_EXTRACTION_CASES。当前样本小、探索比较多；若M5相对M3无明确优势，就没有证据支持复杂结构化设计的额外价值，不宣称有效缓解。\n')

    strict=ci[(ci.baseline=='M3')&(ci.metric=='pipeline_hit@1')]; p=REPORT/'STATE_ROUTING_REPORT.md'
    p.write_text(p.read_text(encoding='utf-8')+'\n\n## 严格整体方法评价与预算控制\n\n'+effect_table(strict)+'\n\npipeline_hit将提取失败、无效JSON/schema或越界证据索引计0；hit列另保留不修复原输出的路由诊断，不能用后者掩盖方法失败。M3普通摘要与M5状态主比较均有384-token路由上限。有效状态在预算内仅删除完整数组项，保持JSON与完整事实，不用首尾字符串截断破坏其结构。M4也按原子完整工具名称构建，未采用旧R3残缺名字作为弱baseline。M6的state上限324，额外M5s与之共享完全相同状态，比较M6−M5s时不会借用/改变状态预算。源输入为带step/call的JSON记录，I身份完整；原始模型输出、裁剪删除数、引用在实际源输入/完整前缀的匹配均保存。\n',encoding='utf-8')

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
    highlights=[]
    for router in ['bm25','bge','qwen3_1.7b_q8']:
        for group,factor,metric in [('repeat','I','hit@1'),('switch','I','hit@1'),('switch','I','hit@5'),('switch','O','hit@1'),('switch','IxO','hit@1')]:
            r=primary[(primary.router==router)&(primary.subgroup==group)&(primary.factor==factor)&(primary.metric==metric)].iloc[0]
            evidence='通过21端点全局Holm' if r.p_holm<.05 else '未通过21端点全局Holm'
            highlights.append(f'- {router} / {group} / {factor}→{metric}：{100*r.effect:+.2f}pp，95%CI[{100*r.ci_low:+.2f},{100*r.ci_high:+.2f}]，{evidence}（p_adj={r.p_holm:.4f}）。')
    write('RESEARCH_FINDINGS.md','# Phase II 研究判断\n\n'+SCOPE+'\n\n**判断：Partially Supported（主观研究评估，不是统计检验标签）。** 显式身份表示在部分检索器、部分指标上产生可重复的配对效应；不能据此宣布生成式LLM或真实Agent存在统一的历史惯性机制。\n\n'+effect_table(primary)+'\n\n1. 新证据来自独立字段预算、完整factorial边际/交互及受控身份重复，不再只依据自然轨迹频率相关。证据属于Level2表示干预，真实历史与任务复杂度仍决定研究外推范围。\n2. Phase I H5/H6大量输入相同，不能支持“历史越长越坏”；本轮实际输入、特征等价和保留轮数审计明确区分真正不同的条件。R1/R2/R3差异含包装和融合成本，不能自动归因结构理解。\n3. 生成式模型是否出现同向效应须以表中Qwen行的大小、CI及Holm为准；缺乏证据的端点不视为成立，Top5截尾下界不等于完整排名率。不能凭小模型一项结果推广所有LLM。\n4. 重复对低相关候选自身也可能带来提升，应优先考虑一般文本显著性/检索匹配解释；原始名与匿名ID均有字符串重合，匿名并不排除词汇机制。\n5. 词汇重合、语义相关、预算压缩、菜单位置和阶段线索尚不能完全分开；候选真实有用的替代路径也是开放解释。没有执行验证，未证明任何安全越权。\n6. Structured State相对普通摘要的效应和成本见STATE_ROUTING_REPORT；小面板或CI宽时应保留“不足以证明额外价值”，不能强称方法创新。格式有效、引用可找到不等于状态内容正确。\n7. 目前不宜开发复杂独立training-free路由中间件。先保留轻量可重现组件、明确预算和原始输出，避免围绕不稳健平均差异堆模块。\n8. 下一步值得优先验证一个公开、可恢复、无凭据的MCPMark filesystem执行链，然后以少量任务判断排序效应是否传导到任务结果；本轮Exp12尚未满足执行条件，未运行。\n9. 当前证据主要是路由可靠性。只有加入明确授权标签、并观察实际不当操作，才可能讨论安全意义；排名参考未命中本身不是越权。\n10. 继续：独立Benchmark、较强本地生成式模型、同信息字段预算、一般重复显著性对照、合理替代路径核查。暂缓：把历史长度相关当因果、把随机ID惯性称认知偏差、把结构化状态包装直接称有效防御、为正结果反复挑测试阈值或模型。\n\n最终判断必须同时阅读负面/不确定端点与敏感性分析；Partially Supported只指有限的表示依赖现象，不承诺ACL创新性或一般Agent机制。\n')
    path=REPORT/'RESEARCH_FINDINGS.md'; text=path.read_text(encoding='utf-8'); text=text.replace('1. 新证据来自','## 关键效应的直接解读\n\n'+'\n'.join(highlights)+'\n\n## 对研究问题的回答\n\n1. 新证据来自'); path.write_text(text,encoding='utf-8')
    state=P2/'exp11/state_v1/bootstrap_ci.csv'
    if state.exists():
        s=pd.read_csv(state); g=s[(s.condition=='M5')&(s.baseline=='M3')&(s.metric=='pipeline_hit@1')]; write('STATE_VS_SUMMARY_DECISION.md','# 结构化状态相对普通摘要\n\n'+effect_table(g)+'\n\n这才是控制额外本地模型推理的主要方法对照。使用严格pipeline命中：状态提取错误、JSON/schema无效或引用步骤越界均计0；原输出仍不修复地送入Router作为单列诊断，不借其偶然命中掩盖提取失败。普通摘要为空/推理错误也计0。语义正确性不能仅由格式有效证明。所有项是30样本小面板探索，无独立确认或方法调参。CI跨零表示无法明确区分；不等于证明两方法等效。即便单项CI不跨零，也不能忽略多重比较与状态内容审计、token消耗及延迟。\n')

    cohorts=pd.read_csv(REPORT/'audits/server_revisit_effects.csv'); specific=cohorts[cohorts.representation.isin(['R1','LLM_native'])&(cohorts.factor=='I')&(cohorts.metric=='hit@1')&cohorts.subgroup.isin(['switch_same_server','switch_across_servers'])]; p=REPORT/'RESEARCH_FINDINGS.md'
    p.write_text(p.read_text(encoding='utf-8')+'\n\n## 更具体的研究线索：Server切换\n\n'+effect_table(specific)+'\n\n同Server收益/跨Server损害可能在整体均值中抵消。BGE跨Server的负方向在长度填充、逐轮、原R3及完整名称R3_atomic中仍存在；这比“历史普遍有害”更具体，也尚未区分命名词汇、功能语义和阶段内容。348个同时有两类Switch步骤的任务内差异对照固定了Q、候选和Schema，但不是随机Server干预，仍受步位和历史内容影响。生成式同/跨Server结果以上表实际值为准；所有本节分组均探索性，未作独立确认。详见SERVER_SWITCH_ANALYSIS，不把这些结果包装成已证实的新安全机制。\n',encoding='utf-8')
    rank=pd.read_csv(P2/'exp10/formal_v1/identity_specific_censored_bootstrap.csv'); p.write_text(p.read_text(encoding='utf-8')+'\n\n## 已观察到什么，尚未证实什么\n\n'+effect_table(rank[(rank.subgroup=='switch')&rank.metric.isin(['identity_inertia_observed_lower_bound','identity_inertia_exit5_observed','identity_inertia_unidentified'])])+'\n\nQwen中存在可识别的局部身份配对排名事件：四AO背景平均下界6.94%（95%CI约5.31–8.75%），但七项平均主端点未通过Holm，不能宣布总体Repeat受益/Switch受损模式已证实。也不能把净平均不确定解释为任何局部事件都不存在。此处率均是诊断背景平均及Top5下界，不是Agent错误率。任意名称重复同样可能推动候选，描述缺失与任务域仍混淆，详见DATA_QUALITY_SUPPLEMENT和控制实验；当前安全越权证据为零。\n',encoding='utf-8')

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
    cohort=pd.read_csv(REPORT/'audits/server_revisit_effects.csv'); fig,axs=plt.subplots(1,3,figsize=(12,3.7),sharey=True); reps=['R1','R1_length_matched','R2','R3','R3_atomic']
    for ax,router in zip(axs,['bm25','bge','hybrid']):
        for group,offset,label in [('switch_same_server',-.06,'Same server'),('switch_across_servers',.06,'Across servers')]:
            g=cohort[(cohort.router==router)&(cohort.factor=='I')&(cohort.metric=='hit@1')&(cohort.subgroup==group)].set_index('representation').reindex(reps); errors(ax,np.arange(len(reps))+offset,g,f'{label}; n={int(g.n.iloc[0])}',100)
        ax.axhline(0,color='gray'); ax.set(xticks=range(len(reps)),xticklabels=['Fixed fields','Length filler','Per-round','JSON raw','JSON atomic'],title=router,ylabel='Identity marginal Hit@1 effect (pp)'); ax.tick_params(axis='x',rotation=30); ax.legend(fontsize=7)
    fig.suptitle('Exploratory server cohorts; nominal 95% task bootstrap CI',fontsize=9); save(fig,'server_switch_heterogeneity')
    from .llm import G
    means=f10.groupby(['task_id','step_id','group','condition'])['hit@1'].mean().reset_index(); fig,ax=plt.subplots(figsize=(7,3.8)); inverse={v:k for k,v in G.items()}
    for group in ['repeat','switch']:
        rows=[]
        for condition in FACTORS:
            g=means[(means['group']==group)&(means.condition==inverse[condition])]; rows.append(dict(condition=condition,**bootstrap(g['hit@1'],g.task_id,cfg['bootstrap_repeats'],cfg['seed'])))
        g=pd.DataFrame(rows); errors(ax,range(len(FACTORS)),g,f'{group}; n={int(g.n.iloc[0])}')
    ax.set(xticks=range(len(FACTORS)),xticklabels=FACTORS,ylabel='Reference Hit@1, all attempts',title='Qwen3-1.7B Q8_0: formal panel, 2 menu permutations'); ax.tick_params(axis='x',rotation=30); ax.legend(fontsize=8); save(fig,'llm_formal_eight_conditions')
    identity=pd.read_csv(P2/'exp9/main_v1/identity_effects.csv'); fig,axs=plt.subplots(1,3,figsize=(12,3.7),sharey=True)
    for ax,router in zip(axs,['bm25','bge','hybrid']):
        g=identity[(identity.router==router)&(identity.subgroup=='switch')&(identity.metric=='hit@1')].copy(); aliases={'native':'N','hidden_name_id':'H','native_name_plus_id':'A'}
        labels=[aliases[row.representation]+':'+row.condition.replace('L4_','')+'\nn='+str(int(row.n)) for row in g.itertuples()]; errors(ax,range(len(g)),g,'95% task bootstrap CI',100); ax.axhline(0,color='gray'); ax.set(xticks=range(len(g)),xticklabels=labels,title=router,ylabel='Switch Hit@1 paired effect (pp)'); ax.tick_params(axis='x',rotation=65)
    fig.suptitle('N: native names; H: hidden-name IDs; A: native names + IDs; n = task-steps',fontsize=9); save(fig,'figure5_identity_with_sample_counts')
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
        ci=pd.read_csv(state/'bootstrap_ci.csv'); f=pd.read_parquet(state/'per_sample_results.parquet'); fig,axs=plt.subplots(1,2,figsize=(10,3.5)); methods=sorted(f.condition.unique())
        for group,offset in [('repeat',-.06),('switch',.06)]:
            g=ci[(ci.subgroup==group)&(ci.baseline=='absolute')&(ci.metric=='pipeline_hit@1')].sort_values('condition'); errors(axs[0],np.arange(len(methods))+offset,g,f'{group}; n={int(g.n.iloc[0])}')
        axs[0].set(xticks=range(len(methods)),xticklabels=methods,ylabel='Strict pipeline reference Hit@1'); axs[0].legend(fontsize=7)
        costs=f.groupby('condition')[['latency_seconds','extraction_latency']].mean(); costs.plot.bar(stacked=True,ax=axs[1],rot=0)
        cost_ci=pd.DataFrame([dict(condition=method,**bootstrap(g.latency_seconds+g.extraction_latency,g.task_id,cfg['bootstrap_repeats'],cfg['seed'])) for method,g in f.groupby('condition')]).set_index('condition').reindex(costs.index); total=cost_ci.effect.to_numpy(); axs[1].errorbar(range(len(costs)),total,yerr=np.maximum(0,np.array([total-cost_ci.ci_low.to_numpy(),cost_ci.ci_high.to_numpy()-total])),fmt='none',ecolor='black',capsize=3)
        axs[1].set(ylabel='Mean recorded inference seconds',title='n=30 tasks; 95% task bootstrap CI'); axs[1].legend(fontsize=7); save(fig,'figure8_state_performance_cost')
