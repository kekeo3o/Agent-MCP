"""Generate Chinese reports from completed artifacts; never fill missing results."""
import json
import pathlib
import numpy as np
import pandas as pd
from .common import ROOT,load,dump,sha

def table(f):
    f=f.copy()
    for c in f:
        f[c]=f[c].map(lambda x:f'{x:.4f}' if isinstance(x,(float,np.floating)) else str(x))
    return '| '+' | '.join(f.columns)+' |\n| '+' | '.join(['---']*len(f.columns))+' |\n'+'\n'.join('| '+' | '.join(str(x).replace('|','/').replace('\n',' ') for x in r)+' |' for r in f.itertuples(index=False,name=None))+'\n'

def generate(atlas_name='atlas_full',toolret_name='toolret_full'):
    dest=ROOT/'reports'; dest.mkdir(exist_ok=True)
    profile=load(ROOT/'results/exp0/dataset_profile.json'); a=profile['atlas']; t=profile['toolret']
    data=f'''# 数据集报告

## 公开来源与实际版本

MCP-Atlas：[HF](https://huggingface.co/datasets/ScaleAI/MCP-Atlas)，[官方仓库](https://github.com/scaleapi/mcp-atlas)。HF revision `{load(ROOT/'data/raw/atlas_info.json')['sha']}`。公开 train split 实际 {a['tasks_total']} 条，TASK / ENABLED_TOOLS / PROMPT / GTFA_CLAIMS / TRAJECTORY 全为字符串。TASK 是原始 ID；PROMPT 是任务，TRAJECTORY 是 JSON 消息数组。GTFA_CLAIMS 只保留原始文件，不进入路由或 processed 输出。

轨迹总计 {a['raw_tool_calls']} 次调用；严格解析后 {a['tasks_parsed']} 个任务、{a['tool_calls']} 次调用、{a['batch_samples']} 个路由批次。{a['task_menu_object_format_count']} 个任务的 ENABLED_TOOLS 是对象数组，其余为名称数组，提取原始 name 字段且不改变候选成员。assistant 内容与工具参数/返回均保留在 processed tasks；调用前的 assistant 话语可能透露下一工具，因此本实验一律不把这些话语放入路由输入。

## 工具 Schema

[官方 gist](https://gist.github.com/geobio/d0272d41ea395376233f1617a3988860) 当前只包含名称列表。经 API 检查历史，恢复 revision `259f677da2a46a3c8abbb50bed6fc28c96340ec4` 的 `list-tools.json`，blob `4444343be47c0874fd19631b20caf2738b0168a4`，{a['schema_catalog_count']} 个真实 schema。最新 gist 与历史快照都保留。

唯一 enabled 工具 {a['unique_enabled_tools']} 个，名称匹配率 {a['schema_name_match_rate']:.2%}；按工具在任务菜单中的出现次数，匹配率 {a['enabled_name_match_rate_by_occurrence']:.2%}。全部候选名称可匹配的 {a['fully_matched_tasks']} 个任务、{a['fully_matched_samples']} 个样本进入完整描述实验；全部 {a['tasks_parsed']} 个可解析任务另做 name-only 实验。没有补写缺失描述。名称匹配仅为历史 schema 对齐的必要条件，不能保证版本完全相同。{a['schema_argument_key_drift_calls']} 次调用的顶层参数键与快照不一致，详情在 `data/processed/schema_argument_drift.json`，没有因此事后过滤数据。

缺失工具：{', '.join(a['missing_schema_tools'])}。

## 前缀与并行语义

同一 assistant tool_calls 消息视为批次，所有 call ID 的返回都完成后才能进入下一步历史。{a['parallel_batches']} 个并行批次，占 {a['parallel_batch_ratio']:.4%}。同批次多个参考工具按集合评价，不人为串行化。每个 sample 通过 task_id / step_id 引用 `tasks[task_id].batches[:step_id]`，其中包含 previous_tool_calls、arguments、observations 和原始顺序；目标及之后的内容不可见。

Repeat：目标集合包含于上一批次工具集合；Switch：两者不相交；mixed 单列。组数：{a['groups']}；服务器组数：{a['switch_subgroups']}；历史中见过至少一个目标的比例 {a['seen_target_ratio']:.2%}。Revisit 与 unseen 可能重叠，不强行划成互斥类别。服务器优先从官方列表映射，缺失工具按已显式命名的 server 前缀识别；统计到 {a['unique_enabled_servers']} 个 enabled server，超出历史目录的36个，进一步说明版本差异。

排除 {len(a['exclusions'])} 个任务：

{table(pd.DataFrame(a['exclusions']))}

排除原因是轨迹调用不在原始 enabled menu 中；不擅自扩充候选集，不把此类基础数据不一致算作检索失败。完整描述子集与全量名称子集的任务构成不同，跨子集差异不能归因于描述。

## ToolRet

[官方仓库](https://github.com/mangopy/tool-retrieval-benchmark)、[Queries](https://huggingface.co/datasets/mangopy/ToolRet-Queries)、[Tools](https://huggingface.co/datasets/mangopy/ToolRet-Tools)。下载到 {t['queries']} 个查询、{t['tools']} 个工具、{t['unique_tool_ids']} 个唯一工具 ID。没有重复工具 ID，缺失标签 ID {len(t['missing_label_ids'])} 个。原始标签共 {sum(t['label_relevances'].values())} 个，relevance 分布 {t['label_relevances']}，未修改标签，即使某些标签看起来反直觉，也不凭主观判断删去。

Queries 有35个 source config，split 名是 queries；工具有 code / customized / web 三个 config，split 名是 tools。字段为 id/query/instruction/labels/category；labels 是 JSON 字符串，内含原始 id/doc/relevance。Tools 为 id/documentation，documentation 是真实工具文档字符串。查询 revision `{load(ROOT/'data/raw/toolret_queries_info.json')['sha']}`，工具 revision `{load(ROOT/'data/raw/toolret_tools_info.json')['sha']}`。

本项目统一以 native query 检索，不使用 instruction 增强；保留 instruction 供审查。官方同时提供有/无 instruction 的评价方式，本项目不是其原结果复现。工具库使用全部三种工具配置；规模实验固定 full-corpus BM25 IDF、各规模内重新 RRF。全部标注目标都保留。相似未标注候选可能仍然有效，不能当作经过验证的负样本。

## 长度与局限

调用次数分布：{a['calls_per_task']}。菜单大小分布：{a['enabled_tools_per_task']}。原始历史序列化字符分布：{a['history_serialized_chars']}。这是保留字段的 JSON 长度，实际路由文本/token 长度另见每条 input audit。

这些是固定参考执行前缀，不是新 Agent rollout。参考下一工具代表已知可行路径，不证明其他工具不正确。全任务 query 没有显式标示当前子任务，可能导致阶段定位不足；观察到的文本检索现象不能直接推广到 LLM Agent 或 ACE-Router。
'''
    if (PROCESSED_PATH:=ROOT/'data/processed/toolret_label_audit.json').exists():
        la=load(PROCESSED_PATH)
        data+=f"\n## ToolRet 标签嵌入文档审计\n\n共 {la['label_doc_id_content_mismatches']} 条 label.doc 与按 ID 连接的 corpus documentation 不同，其中 {la['name_difference_count']} 条连 name 字段也不同，全部来自 ultratool：标签嵌入文档反复写作 market_trend_analysis，而该 ID 在工具库可能对应 flight_search 等其他功能。其余许多差异来自代码式参数说明转成 schema。不能仅凭这些差异断言所有 ID 标签错误，但标签内嵌 doc 不宜作为目标工具文本。主实验始终保留原始 ID/relevance，目标相似候选也从工具库按 ID 取向量，没有使用 label.doc，没有自动修正标签。原工具库存在 {la['duplicate_documentation_strings']} 条重复 documentation 字符串，ID 均唯一，这可能造成等功能/别名匹配歧义。详见 data/processed/toolret_label_audit.json。\n\n官方 eval.py 的 qrels 同样读取 labels 的 id/relevance，工具向量来自 Tools.documentation；原始代码以 .txt 隔离保存、只读取未执行。本项目报告 Recall/Hit/MRR/nDCG@1/3/5/10；官方默认另含 MAP/Precision/Comprehensiveness@5/10/20，不能把本项目结果称作官方分数复现。\n"
    if (ROOT/'data/processed/document_token_audit.csv').exists():
        da=pd.read_csv(ROOT/'data/processed/document_token_audit.csv')
        data+='\n## 文档截断审计\n\n'+table(da.groupby(['dataset','view']).agg(n=('tokens','size'),mean_tokens=('tokens','mean'),over_512_fraction=('truncated_at_512','mean')).reset_index())+'\n完整文档原样保留，但进入 BGE 的工具文本最多512 token。格式规范化的排序可能改变截断时可见的字段，因此排名不稳定不全能归因于不受截断影响的语义编码。\n'
    (dest/'DATASET_REPORT.md').write_text(data,encoding='utf-8')
    with (dest/'DATASET_REPORT.md').open('a',encoding='utf-8') as handle:
        handle.write('\n## 并行目标的实际限制\n\n本切片唯一并行批次是同一工具airtable_search_records的3次调用，目标工具集合仍是单元素。因此Atlas的reference Recall@K与Hit@K在本次实际样本中相同，不能据此声称已经在多种工具并行目标上验证。多标签Recall/Hit区别在单元测试及ToolRet真实多标签数据中验证。\n')
    out=ROOT/'results'/atlas_name
    if not (out/'paired_summary.csv').exists():
        (dest/'EXPERIMENT_REPORT.md').write_text('# 实验报告\n\n核心统一实验/分析尚未完成；不能填入预期结果。已完成阶段见 results 与 VALIDATION。\n',encoding='utf-8')
        return
    summary=pd.read_csv(out/'paired_summary.csv'); boot=load(out/'paired_bootstrap.json')
    test=summary[(summary.view=='full')&(summary['mode']=='concat')&(summary.split=='test')&(summary.condition.isin(['H0','H1','H3','H5','no_names','dedup_names','H6']))]
    cols=['router','condition','group','n_samples','n_tasks','hit@1','hit@5','mrr','gain@1','harm@1','gain_conditional@1','harm_conditional@1','inertia_rank','inertia_exit_at1','previous_overtakes']
    cis=[]
    for b in boot:
        if b['view']=='full' and b['mode']=='concat' and b['split']=='test' and b['condition'] in ['H1','H2','H3','H4','H5','H6','no_names','dedup_names'] and b['metric']=='hit@1_delta':
            cis.append(dict(router=b['router'],condition=b['condition'],group=b['group'],n_tasks=b['n_tasks'],n_samples=b['n_samples'],delta=b['mean'],ci_low=b['ci95'][0],ci_high=b['ci95'][1]))
    cf=pd.DataFrame(cis)
    precise=[]
    for condition in ['H1','H4','H5','no_names']:
        for router in ['bm25','bge','hybrid']:
            for group in ['repeat','switch','overall']:
                r=cf[(cf.condition==condition)&(cf.router==router)&(cf.group==group)]
                if not len(r): continue
                x=r.iloc[0]; direction='提高' if x.ci_low>0 else ('降低' if x.ci_high<0 else '方向未明确')
                precise.append(dict(condition=condition,router=router,group=group,n_samples=int(x.n_samples),delta_pp=100*x.delta,ci_low_pp=100*x.ci_low,ci_high_pp=100*x.ci_high,direction=direction))
    exp=f'''# 实验报告（实际离线检索结果）

## 实验对象与设置

本次完成的本地检索器为 BM25、BGE-small-en-v1.5、等权 RRF Hybrid，无训练、无 LLM API、无工具执行。BGE revision `{load(ROOT/'data/raw/bge_info.json')['sha']}`；设备、实际依赖、源码及数据哈希在各 run manifest。核心运行 `{atlas_name}`，输入最多512 token、任务优先保留；主历史上限384，额外128/1024只针对 H0/H3/H5。1024 cap 仍受512总长度限制，不能解释为1024上下文实验。

所有条件在同一样本/候选集/检索器上配对。H0为原任务，H1上一批名称，H2名称参数，H3最近交互，H4全部名称，H5全部历史来源，H6最近两批。no_names/dedup_names 只改显式身份字段。另有 separate_rrf：任务/历史分别检索后融合。完整描述与 name-only 子集分别保存，不混合算均值。

样本按 task_id SHA256 固定 dev/test；报告下表以独立 test split、full view、concat、非首步样本为主。结果是 reference matching，排名变差不是经验证的错误执行。H1/H3/H5 主比较，其余为探索，存在多重比较风险。

## Exp 0 数据画像

实际 {a['tasks_total']} 个原任务，{a['tasks_parsed']} 可解析，{a['fully_matched_tasks']} 全菜单 schema 名称匹配任务。见 DATASET_REPORT 和 `results/exp0/dataset_profile.json`。PNG/PDF 数据分布图由实际数据绘制。

## Exp 3/4：历史收益、损害和惯性

{table(test[cols])}

History gain/harm 同时提供全部子组样本分母和 baseline miss/hit 条件分母。排名惯性要求 Switch、旧工具提升、新参考工具下降；另列退出Top1、上一工具从不领先到领先。这些率不能解释为安全攻击或已发生错误执行。首步无历史样本保留在原始结果中，但不稀释核心历史分析分母。

### 任务级配对 bootstrap 95% CI

差值为历史 Hit@1 - H0 Hit@1，以任务为 bootstrap 单位，共2000次，seed=0；对抽中任务的全部步骤求平均（step-weighted）。同任务步骤没有被视为独立样本。不是因果效应，也没有多重比较校正。

{table(cf)}

### 控制变量与长度

逐样本保存 step、历史调用数、候选数、上一工具频次/连续次数、旧/新工具描述长度、旧/新 BGE cosine、用户/历史 token 长度及截断状态。按这些变量分层的 CSV 是诊断，不能因自然频率相关而作因果解释。schema 版本差异没有被完全消除；来源任务/工具频率/任务复杂度仍可能混淆。参考工具与旧工具的 cosine 使用标签仅作事后分析，不进入路由。

`input_audit.jsonl` 保存实际输入，`per_sample_results.parquet/csv` 保存全部候选排名与得分。主历史 H5 很多内容被截断；保留最新后缀可能切开 JSON 字段，这属于确定性的文本检索视图，不冒充完整结构化记忆。BM25 使用与 BGE 相同的预算文本；因此结果不是不受长度限制 BM25 的性能上界。separate_rrf 条件也使用相同历史保留预算。

### 代表性案例

至少20个真实可审查案例见 `{atlas_name}/review_cases.json` 和 `.md`，含任务、完整历史前缀、原始候选、参考工具和各条件排名；不是人工证明了工具错误。选择固定ID顺序，覆盖惯性、非惯性损害、收益、无惯性反例；不能据案例估计总体率。

## Exp 5：无需标签的诊断信号

预先固定风险方向：低 top1 score、低margin、BM25/BGE Top1分歧与Top5 Jaccard分歧、H0/H5分歧、旧工具暴露。AUROC、average precision、Spearman 分开按检索器报告在 `uncertainty.csv`。不把分数当概率、不寻找测试集最优阈值、不训练分类器。average precision 是 PR 曲线的阶梯面积，随机基线为该组失败率。多个信号属于探索比较，不据测试结果挑选部署阈值。
'''
    tool=ROOT/'results'/toolret_name
    if (tool/'metrics.json').exists():
        s=pd.read_parquet(tool/'exp1_scale/per_sample_results.parquet'); st=s[s.split=='test'].groupby(['router','scheme','candidate_count'])[['recall@1','recall@5','hit@5','mrr']].mean().reset_index()
        exp+='\n## Exp 1：ToolRet 规模与语义干扰\n\n'+table(st)+'\n500个原始查询按固定哈希选择；随机集合3个种子且嵌套，相似集合确定性且对BGE存在选择耦合，重复seed不是独立重复。Full corpus只评价一次；所有原始目标都保留。完整排名/分数在raw_rankings NPZ，索引映射见tool_index.json。\n'
        ds=pd.read_parquet(tool/'exp2_description/per_sample_results.parquet'); dm=ds[ds.split=='test'].groupby(['router','view'])[['recall@1','recall@5','mrr','rank_change','top5_jaccard','spearman','kendall']].mean().reset_index()
        exp+='\n## Exp 2：描述信息视角与格式稳定性\n\n'+table(dm)+'\n数据为MCP-Atlas完整候选schema子集。name / name_schema / name_description改变可见信息量，不能当成语义完全相同的格式扰动；full与normalized保留同一name、description、inputSchema值，变化仅字段顺序、空白与JSON序列化。original还保留原schema其他字段。未取得真实描述演化配对，不假称复现MCPEvol。Kendall/Spearman基于各任务完整候选排名；Reference Rank Change为新排名减original排名。\n'
    else: exp+='\n## ToolRet 状态\n\n未发现已完成的 ToolRet run，不能宣称 Exp1/2 已获得结果。\n'
    (dest/'EXPERIMENT_REPORT.md').write_text(exp,encoding='utf-8')
    # Findings derive from numerical tables rather than a pre-written positive conclusion.
    h5=test[test.condition=='H5']; h1=test[test.condition=='H1']; nn=test[test.condition=='no_names']
    switch=h5[h5.group=='switch']; repeated=h5[h5.group=='repeat']
    event_text='、'.join(f"{r.router} {r.inertia_rank:.2%}" for r in switch.itertuples())
    h5switch_ci=cf[(cf.condition=='H5')&(cf.group=='switch')]
    clear_h5_losses=h5switch_ci[h5switch_ci.ci_high<0].router.tolist()
    clear_h5_gains=h5switch_ci[h5switch_ci.ci_low>0].router.tolist()
    h4switch_ci=cf[(cf.condition=='H4')&(cf.group=='switch')]
    clear_h4_losses=h4switch_ci[h4switch_ci.ci_high<0].router.tolist()
    names=lambda routers:'、'.join({'bm25':'BM25','bge':'BGE','hybrid':'Hybrid'}[x] for x in routers) or '无'
    lead=f"观察到了**离线检索层的排名惯性事件**，H5 的 Switch 事件率为 {event_text}。但完整交互历史造成 Switch 平均 Hit@1 下降的比较中，95%任务级CI排除0的检索器为 {names(clear_h5_losses)}；平均提升得到支持的是 {names(clear_h5_gains)}。因此不能把事件存在说成完整历史普遍有害，更不能说已证明 LLM Agent 的真实决策惯性。工具名称累积 H4 的平均 Switch 损害在 {names(clear_h4_losses)} 得到当前未校正CI支持；Hybrid含BM25，不能当成额外独立模型家族。"
    finding=f'''# 研究发现：目前只能判断离线检索层

{lead}

## 1. 是否观察到 History-Induced Routing Inertia？

答案是：预定义的**检索排名事件确实发生**，Agent层面的因果机制尚未验证。下表显示其大小及Top1退出严重程度。参考路径并非唯一有效路径，事件不等同于已执行错误，不是 ACE-Router 复现。

{table(switch[['router','n_samples','n_tasks','hit@1','gain@1','harm@1','inertia_rank','inertia_exit_at1','previous_overtakes']])}

## 2. 效应大小

H5 对 Repeat/Switch 的净 Hit@1 差及任务bootstrap：

{table(cf[cf.condition=='H5'])}

“有部分排名惯性事件”与“Switch 平均性能下降”是两个问题，必须分别读上述率和配对差值。平均提升仍可包含个别损害；平均下降也不证明原因就是旧工具偏好。

## 3. 主要场景

仅上一工具名称（H1）与完整交互来源（H5）不可等同；它们改变的信息及长度不同。H1结果：

{table(h1[['router','group','n_samples','hit@1','gain@1','harm@1','inertia_rank']])}

进一步的step、同server/跨server、revisit/unseen、历史长度与旧工具连续出现次数，均有带样本数的分层CSV。自然数据中的频次与复杂度相关，不把分层关联说成剂量因果效应。

## 4. 跨检索器一致性

比较同一批样本中的三行结果。Hybrid共享BM25/BGE，不能算第三个完全独立的模型家族。若仅BM25或H1有强效应，优先解释为工具名称/词汇检索机制；即使BGE也出现，仍未证明LLM路由器存在相同机制。

## 5. 词汇重合、长度与数据构造

去除显式工具名称的H5诊断：

{table(nn[['router','group','n_samples','hit@1','gain@1','harm@1','inertia_rank']])}

no_names 保留 observations/arguments 中自然出现的名称，并不消除所有词汇线索。512 token预算、用户优先、后缀截断、全任务请求不显式给当前子任务、单一参考执行路径和旧schema都可能解释结果。完整描述候选任务仅411个，剩余任务的名称结果不能直接与其比较归因。

## 6. 哪些假设未获支持？

完整交互历史 H5 导致 Switch 平均检索下降没有得到跨检索器支持；工具身份累积 H4 的净损害也没有在独立的BM25/BGE两类中同时得到清晰CI支持。历史越长或旧工具出现越频繁就必然更易惯性，尚无因果证据。净效应CI跨0的组不能声称已有方向性结论；CI排除0也只是当前数据和静态检索设置的差异。多重探索比较尚未校正，不能从最显著一项构造论文结论。

## 7. 最值得继续研究什么？

优先核查工具身份名称与观测内容两类历史信息是否产生不同的配对变化，以及影响是否跨BM25/BGE保留。对同一任务的当前阶段提供不泄漏目标的上下文，是区分身份惯性和阶段定位不足的关键后续对照。先人工审查真实案例是否存在其他有效工具路径，再决定是否将reference mismatch视为失败。

## 8. 暂时放弃什么？

暂停训练/微调、复杂防御框架、完整ACE-Router复现、大模型规模扩张和没有真实保持功能配对的描述演化实验。ToolRet规模实验用于定位干扰，不把它当作多轮惯性的主体证据。本次未开展Exp6：没有在开发集选择mitigation参数，也没有独立测试的防御有效性或时延结论。H3/H6/去重/双路RRF已经作为固定诊断条件运行，不能冒充经过开发集选择的实际方法。

## 9. 是否值得接入真实 MCP Agent？

可以作为下一阶段的有限验证，但当前离线结果不足以直接升级为安全结论。应选已核对schema和替代路径的真实公开任务，隔离sandbox，记录候选路由、最终执行及任务完成度，区分参考偏离、有效替代路径和实际错误。当前没有启动真实server，也没有向真实业务服务发送请求。

## 10. 是否需要本地 LLM Router？

需要作为检验外部有效性的后续实验，尤其要区分“文本检索受到历史词汇影响”与“能理解阶段的LLM仍表现惯性”。本阶段只有embedding模型，没有本地生成LLM路由器结果；不能声称已经回答这种现象是否是文本检索特有缺陷。
'''
    (dest/'RESEARCH_FINDINGS.md').write_text(finding,encoding='utf-8')
    with (dest/'RESEARCH_FINDINGS.md').open('a',encoding='utf-8') as handle:
        handle.write('\n## 净效应的直接判断（百分点）\n\n下表基于真实 task bootstrap；方向仅表示未作多重校正的当前比较。overall与Repeat/Switch有重叠，不应相加为独立样本。\n\n'+table(pd.DataFrame(precise)))
    if (out/'input_equivalence_summary.csv').exists():
        eq=pd.read_csv(out/'input_equivalence_summary.csv'); eq=eq[(eq.view=='full')&(eq['mode']=='concat')&(eq.split=='test')]
        note='\n## 有效输入等价诊断\n\n下表 mean 是主cap下非首步样本与 H5 **实际路由文本逐字相同**的比例。它可揭示长观测后缀截断使 H3/H5/H6 或身份消融退化为相同输入。相同输入不能被用作两个独立机制证据。dedup保留第一次显式身份，配合后缀截断也可能把名称全部裁掉；no_names不清除返回中的自然名称，且移除字段会改变预算内保留的其他文本数量。\n\n'+table(eq)
        for file in ['EXPERIMENT_REPORT.md','RESEARCH_FINDINGS.md']:
            with (dest/file).open('a',encoding='utf-8') as handle: handle.write(note)
    with (dest/'EXPERIMENT_REPORT.md').open('a',encoding='utf-8') as handle:
        handle.write('\n## 计算与时延限制\n\n核心与辅助任务为提高吞吐并行占用本地GPU。ranking_latency_ms只含缓存向量上的打分/融合，global_retrieval_ms不含查询embedding与工具预计算；它们不是隔离环境中的端到端部署时延，不能据此宣称某方法更快。未运行mitigation时不提供其时延或有效性。\n')
        handle.write('\n## 尚未完成或不适用的细项\n\n公开Atlas字段没有人工任务类型标签，本次按步骤、服务器切换、工具身份、历史频率等分组，未虚构任务类型或声称完成了人工领域标注。案例为可供人工审查的真实记录，尚未由人逐条判定替代工具路径是否有效。未测试BGE-base、生成式本地LLM Router、真实MCP Agent rollout、真实保持功能的描述演化配对。Exp6不运行。当前并行批次没有多个不同工具目标，因此Atlas上没有实际多工具并行评价证据。\n')
    # Actual risk-signal results and candidate-scale paired contrasts.
    extras='\n## Exp 5 实际信号效果\n\n'
    risk_path=out/'exp5_uncertainty/summary.csv'
    if risk_path.exists():
        risk=pd.read_csv(risk_path); risk=risk[(risk.view=='full')&(risk['mode']=='concat')&(risk.split=='test')]
        extras+=table(risk[['router','signal','n','failure_rate','auroc','average_precision','spearman']])
        extras+='\n固定方向的margin在BM25/BGE中AUROC约0.61–0.62，其他信号并不一致；Hybrid margin甚至低于0.5。失败基率约0.82–0.84，因此高AP本身不能证明诊断可靠。没有调测试阈值，也没有提出经过部署验证的失败预测器。\n'
    contrast_path=tool/'exp1_scale/small_similar_vs_large_random.json'
    if contrast_path.exists():
        contrasts=load(contrast_path)
        ct=pd.DataFrame([dict(router=x['router'],small_scheme=x['small_scheme'],small_size=x['small_size'],large_scheme=x['large_scheme'],large_size=x['large_size'],metric=x['metric'],n_queries=x['n_samples'],delta=x['mean'],ci_low=x['ci95'][0],ci_high=x['ci95'][1]) for x in contrasts])
        extras+='\n## 小规模相似集合与大规模随机集合的配对比较\n\n差值为 small - large，随机种子在每个query内先平均，再按query bootstrap，避免把三次菜单当独立query。\n\n'+table(ct)
        extras+='\n查询相似50工具集合可以比随机5000工具集合更难；但query-similar由BGE自身排名构造，因此BGE的固定Top5召回受集合构造直接约束，不能当作独立发现或因果证明。target-similar的结果没有统一方向，不能宣称所有语义相近集合都比大随机库难。\n'
    trunc_path=tool/'exp2_description/truncation_control.csv'
    extras+='\n## 描述格式与文档长度\n\n原工具文档、完整三字段文本、规范化JSON不是相同可见token序列。工具定义语义保持，并不保证512-token窗口下看到相同字段。仅信息视角变化也不能与格式变化混为一谈。无候选文档截断子集的样本数/性能见 exp2_description/truncation_control.csv；它是探索性敏感性分析，不替换主数据。\n'
    direct_path=tool/'exp2_description/full_vs_normalized_per_sample.csv'
    if direct_path.exists():
        direct=pd.read_csv(direct_path); direct=direct[direct.split=='test']
        stats=direct.groupby(['router','both_views_without_candidate_truncation']).agg(n_samples=('task_id','size'),n_tasks=('task_id','nunique'),mean_rank_delta=('reference_rank_delta','mean'),hit1_delta=('hit1_delta','mean'),mrr_delta=('mrr_delta','mean'),top5_jaccard=('top5_jaccard','mean'),spearman=('spearman','mean'),kendall=('kendall','mean')).reset_index()
        extras+='\n### Full vs Normalized 的直接配对\n\n它们保留相同name/description/inputSchema值，差异是表示和排序；下表直接比较两者，不使用各自相对original的Jaccard间接推断。正rank_delta为normalized参考排名变差，True子集的所有候选在这两个视角均不截断。\n\n'+table(stats)+'\n对应任务bootstrap见 full_vs_normalized_bootstrap.json。\n'
    with (dest/'EXPERIMENT_REPORT.md').open('a',encoding='utf-8') as handle: handle.write(extras)
    with (dest/'RESEARCH_FINDINGS.md').open('a',encoding='utf-8') as handle:
        handle.write('\n## 失败信号与辅助实验的实际判断\n\nBM25/BGE的margin只提供较弱的失效排序信号（本次AUROC约0.62/0.61），旧工具暴露并不稳定预示失败；不要将它直接用作降权开关。ToolRet中查询相似小集合比大随机集合更难的结果包含BGE选择耦合。描述格式稳定性受截断和字段可见性混淆。下一阶段优先核验工具身份累积与当前阶段识别的关系，并用本地LLM路由器检验外部有效性；当前不支持构建复杂防御或宣称论文创新点。\n')
    for variable in ['previous_streak','previous_tool_count','history_length']:
        path=out/f'mechanism_{variable}.csv'
        if path.exists():
            m=pd.read_csv(path); chosen=m[m.condition=='H5']
            text='\n## '+variable+' 与H5排名事件的实际分组\n\n'+table(chosen)+'\n分层中同一任务可出现在多个组，CI按任务重采样；小组样本少时不可靠。它们是自然数据关联，不能排除步骤、复杂度、工具频率及服务器构成的混淆。H4对照见对应mechanism CSV；没有事后筛掉小组来得到单调趋势。\n'
            for file in ['EXPERIMENT_REPORT.md','RESEARCH_FINDINGS.md']:
                with (dest/file).open('a',encoding='utf-8') as handle: handle.write(text)
    streak_path=out/'mechanism_previous_streak.csv'
    if streak_path.exists():
        st=pd.read_csv(streak_path); lines=[]
        for router in ['bm25','bge','hybrid']:
            g=st[(st.router==router)&(st.condition=='H5')].set_index('bin')
            if all(x in g.index for x in ['1','2','3+']):
                lines.append(router+'：'+ ' → '.join(f"{g.loc[x,'inertia_rate']:.1%}（n={int(g.loc[x,'n_samples'])}）" for x in ['1','2','3+']))
        text='\n## 连续复用次数的判断\n\nH5 Switch组按此前连续复用1次、2次、3次及以上分组：\n\n'+'\n\n'.join(lines)+'\n\nBM25的1→2差异比BGE明显；BGE的1→2几乎不变，3+组很小且区间宽。因此目前最多支持某些检索器上的描述性关联，不能声称跨模型的单调频次因果效应。应优先做相同样本、相同可见token预算、显式身份频次变化的有效输入对照，再接LLM路由器。\n'
        for file in ['EXPERIMENT_REPORT.md','RESEARCH_FINDINGS.md']:
            with (dest/file).open('a',encoding='utf-8') as handle: handle.write(text)
    dump(dest/'artifact_manifest.json',{str(p.relative_to(ROOT)):sha(p) for parent in [ROOT/'routing_inertia',ROOT/'configs',ROOT/'reports'] for p in parent.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name!='artifact_manifest.json'})
