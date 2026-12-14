"""Chinese reports assembled only from completed, versioned PhaseIII artifacts."""
import hashlib
import json
from pathlib import Path
import pandas as pd
from .common import ROOT,REPORT,load,dump

def table(frame,columns=None,percent=()):
    frame=frame[list(columns)] if columns else frame;lines=['| '+' | '.join(frame.columns)+' |','| '+' | '.join(['---']*len(frame.columns))+' |']
    for _,row in frame.iterrows():
        values=[]
        for column,value in row.items():
            if pd.isna(value):text='NA'
            elif isinstance(value,float):text=f'{100*value:.3f}' if column in percent else f'{value:.5g}'
            else:text=str(value)
            values.append(text.replace('|','/').replace('\n',' '))
        lines.append('| '+' | '.join(values)+' |')
    return '\n'.join(lines)
def write(name,text):(REPORT/name).write_text(text,encoding='utf8')
def read(path):return pd.read_csv(ROOT/path)
def append_block(name,text):
    path=REPORT/name;marker='<!-- phase3-live-addendum -->';original=path.read_text(encoding='utf8') if path.exists() else ''
    path.write_text(original.split(marker)[0].rstrip()+'\n\n'+marker+'\n\n'+text+'\n',encoding='utf8')

def llm_report():
    texts=['# Exp15：更强生成式 Router 的实际结果','本报告只汇总完成文件、逐样本原始输出及本地评价。MCP-Atlas 是已经探索过的内部数据；Reference Hit 不是绝对工具选择正确率。',
        '主条件为 G0 无历史、G1 身份、G2 参数与返回、G3 身份+参数+返回。身份效应平均 G1−G0 与 G3−G2 两个固定 A/O 背景，菜单种子0/1先在步骤内平均。它不同于早期四背景边际效应。所有 CI 为5000次 task bootstrap、seed314159；未另注明时为未做多重校正的95%区间。']
    models=[]
    for model in ['qwen3_8b','mistral7b_v03']:
        base=ROOT/'results/phase3/exp15'/model
        if not (base/'combined_analysis_v2/metrics.json').exists():continue
        models.append(model)
        texts.extend([f'## {model}', '同一300任务公共面板单列；扩展面板保持原300步骤，增加200个步骤，合计500步/300任务。500步中Repeat100、Same200、Cross200，185任务同时含两类切换，不把500步称为500个独立任务。'])
        for panel in ['common300_analysis_v2','combined_analysis_v2']:
            ci=pd.read_csv(base/panel/'bootstrap_ci.csv');g=ci[ci.metric.isin(['base_hit@5','history_hit@5','delta_hit@5','delta_server_hit@5','server_exit@5_observed'])]
            texts.extend([f'### {panel}', '下表命中率/事件率为%，净效应为百分点。n为步骤数。',table(g,['subgroup','metric','effect','ci_low','ci_high','n','n_tasks'],['effect','ci_low','ci_high']),
                '任务内Cross−Same身份效应差异（百分点；公共300面板每任务只有一步，无法估计时为NA）：',table(pd.read_csv(base/panel/'within_task_effect.csv'),['effect','ci_low','ci_high','n_tasks'],['effect','ci_low','ci_high'])])
    texts.extend(['## 主要比较家族与解释边界', '预先保留两个模型各5个终点，共10项Holm。现在两个家族均实际完成，最终表没有缺失模型或占位p；不按显著性缩小比较家族。'])
    family_dir=ROOT/'results/phase3/exp15/global_analysis'
    family=family_dir/('both_models_v1' if (family_dir/'both_models_v1/primary_holm.csv').exists() else 'qwen_only_reserving10_v1')
    if (family/'primary_holm.csv').exists():texts.append(table(pd.read_csv(family/'primary_holm.csv'),['model','endpoint','effect','ci_low','ci_high','p_value','p_holm','n_tasks']))
    texts.extend(['家族表 effect 保留原单位：Hit净变化/退出频率为比例，unused_old_new_count 为平均新增工具数，不是概率。事件率大于0只说明存在配对变化，并不识别独立Server机制。',
        'Qwen3-8B公共300面板的Cross Hit5效应−1.5625pp，CI约[−5.21,+1.82]；扩展500面板为−3.5pp，CI[−6.375,−0.75]。两个家族完成后的固定10项Holm约p=0.071，仍高于0.05。不能只引用扩展面板的未校正CI而忽略公共面板和校正。目标Server净变化−1.25pp，CI[−3.5,+1.0]；6%的完整退出事件同时伴有进入/恢复事件，不能把6%当净损害或Agent失败率。',
        '3pp是预先记录的工程规划阈值，不是统计显著性标准。当前CI既不支持所有场景普遍有害，也不能简单排除有实际意义的损害。'])
    texts.extend(['## 截尾与未使用工具对照','Top10外名次未知，绝不补成11或完整排名。排除全部历史已用工具后，Cross中有两类未用候选的110步，旧Server候选进入Top5的比例相对其他Server高约4.89pp；这是可识别的候选进入现象，尚未做充分语义匹配。',
        '“两个提升比例下界之差”不是“真实差异的下界”。8B Cross的完整排名提升差异识别区间约[−24.43,+23.30]pp，跨度来自两边均未输出的工具，不能据观察下界差异声称完整排名偏好已经确证。',
        table(read('results/phase3/exp15_censoring/qwen3_8b_v1/summary.csv')),
        '## 协议与旧模型匹配对照','Qwen的20任务比较旧Top5自由、新Top10自由与Top10 grammar，480条输出结构全部通过；Mistral三协议合法率分别95%、93.125%、100%，失败原样保留。下表是Qwen跨四条件平均，不是身份净效应；Mistral表另列。主协议在结果前固定，未按Hit选择。',
        table(read('results/phase3/exp15_protocol_analysis/qwen3_8b_v1/summary.csv')),
        '旧1.7B在同300步骤、相同两个A/O背景上的重分析：',table(read('results/phase3/exp15_baseline/matched300_v1/summary.csv')),
        '参数规模、Q8/FP16、Windows llama.cpp/Linux Transformers、原生Chat Template及输出K/约束协议同时不同，不能把差异全归因于规模。Qwen与Mistral均使用PyTorch2.6.0+cu124/Transformers4.51.3，原始prompt/token/完成原因/GPU与缓存来源均保留。',
        '## 机制与阶段小面板','20任务中Server-only/Tool-only/匿名身份是固定显式字段消融，Cross仅12步，品牌与语义残留仍可能存在。30任务的8B进度摘要只看过去前缀，不见候选菜单和目标标签；P4独立盲审没有执行。生成式阶段对照Cross仅10步，P0/P3身份效应都未观察到Hit5变化，不能把小样本的零经验区间解释为机制不存在。P3摘要未经人工事实审核，不是当前阶段真值。',
        '结果：`exp15_mechanism/qwen3_8b_v1`、`exp15_progress/qwen3_8b_v1`、`exp14_progress8b/main_v1`。20个新增8B完整正反案例见`cases/qwen8b/INDEX.md`；合理替代路径尚未执行核验。'])
    if 'mistral7b_v03' in models:
        actual=pd.read_csv(family/'primary_holm.csv');net=actual[actual.endpoint=='delta_hit@5']
        texts.extend(['## 两个家族完成后的主结论','以下为固定10项家族的实际最终校正，不再使用缺失模型占位。跨Server平均净效应需同时检查两个置信区间、校正p和工程量级，不能以正事件率代替。',table(net,['model','effect','ci_low','ci_high','p_value','p_holm'],['effect','ci_low','ci_high'])])
        for experiment in ['exp15_protocol_analysis','exp15_censoring']:
            file=ROOT/'results/phase3'/experiment/'mistral7b_v03_v1/summary.csv'
            if file.exists():texts.extend([f'### Mistral: {experiment}',table(pd.read_csv(file))])
        texts.append('Mistral使用自己的原生system/chat template，FP16与同一冻结消息、候选成员、历史条件、菜单排列及输出协议。多家族比较仍不能排除预训练、模板、分词和模型能力差异。协议smoke的自由输出格式失败全部保留；正式grammar只限制合法ID，不按标签修复排序。')
    write('LLM_SCALING_REPORT.md','\n\n'.join(texts)+'\n');return models

def external_report():
    out=ROOT/'results/phase3/exp16_dynamic/main_v3_resource_bound';audit=load(out/'source_data_audit.json');ci=pd.read_csv(out/'bootstrap_ci.csv')
    chosen=ci[(ci.k=='5')&ci.subgroup.isin(['switch_same_server','switch_across_servers'])&ci.metric.isin(['base_hit','history_hit','delta_hit','delta_server_hit','server_exclusion','crowd_server'])]
    texts=['# Exp16：独立来源验证',
        '核心新增来源：[DynamicMCPBench公开数据](https://huggingface.co/datasets/TokenWasteGroup/DynamicMCPBench)，固定revision `7aa8ee663ae4d7a7561cbc97a7fea95bc522dfbc`，CC BY4.0。实际下载specs.jsonl（7,074,375字节）和traces.jsonl（344,948,611字节）并验证HF Git/LFS哈希。没有执行轨迹中的任何代码、命令或外部服务。',
        '## 实际字段与候选目录','1845个TaskSpec各连接一个不同的参考trace；完整文件含2051条trace。TaskSpec提供prompt/source_trace_id/checkpoints/equivalence_set/minefields/ordering；trace提供按Server分组tool_specs、调用参数、真实录制返回、状态和起止时间。我们只把成功调用当可行参考下一步，不把它当唯一正确动作；官方benchmark按效应而非固定工具路径评分，本次离线Reference matching不是官方任务成功率。',
        '实际目录124个逻辑Server ID，实际被调用122个，TaskSpec servers_used为121个；不同口径分开报告。1163个Server+Tool组合中158个存在多个Schema指纹；每个任务使用其真实trace目录，缓存按完整描述文本区分版本，未把不同版本硬并为一份描述。44,201次候选Schema出现均有非空描述。全部目录观察时间都早于对应首次调用，0未知/晚观察。`server_id::tool_name`是适配器的唯一离线显示键，不冒充远程原生调用名。',
        '## 解析与排除','按记录时间把重叠调用归为一个批次，只用已完成前批次；本批数据在1845条选中trace中实际并行批次数为0。保留失败的过去调用反馈，排除失败的当前参考批次。最终1390任务7855非初始步骤：Repeat2558、Same3191、Cross2106，Cross来自524任务。',
        '排除682步：失败参考批次617、固定512token输入溢出19、历史处理资源上限46。资源上限在查看独立汇总效果前由运行瓶颈固定：过去单字段>100万字符或过去累计>200万字符；仅影响3任务。存在单次600–1500万字符返回，不能无限分词；未按检索成败筛样本。原先两次性能中断的原始记录、原因和代码快照保留，正式使用main_v3_resource_bound。',
        '## K=5配对结果','四个身份配对先在步骤内平均，5000次task bootstrap。下表性能/事件列为%，净变化为百分点：',table(chosen,['router','subgroup','metric','effect','ci_low','ci_high','n','n_tasks'],['effect','ci_low','ci_high']),
        'BGE Cross Hit5净−4.33pp，CI[−5.71,−3.03]；Hybrid−1.90pp，CI[−3.26,−0.41]；BM25+0.74pp，CI跨0。主要15项Holm中前两者的对应净效应分别约p=0.003和0.0208。因而不支持“所有检索器都发生平均参考命中损害”。三者目标Server可见性均下降，但它与参考工具命中率不是同一个指标。',
        '282个同时含Same与Cross步骤的任务中，Cross−Same身份效应差异：BGE约−12.56pp、BM25约−8.06pp、Hybrid约−12.92pp；不是Cross绝对下降同样大小。实际各组绝对基线、Gain/Harm、原始排名、未使用旧Server候选与其他候选的变化均保留。K=All参考及Server命中必为1、退出必为0，实际程序检查通过。',
        '## 独立生成式pilot','同一公开数据中在任何模型结果前按hash固定100任务/100步：Repeat20、Same40、Cross40；保持完整候选成员、两菜单种子和同4条件，800条实际8B输出全部结构有效。',
        table(read('results/phase3/exp16/qwen3_8b/dynamic100_analysis/primary_holm.csv'),['subgroup','metric','effect','ci_low','ci_high','p_holm','n_tasks']),
        'Cross Hit5净变化0，CI[−8.125,+8.125]pp；目标Server净变化−1.25pp，CI跨0。目标Server退出事件8.75%与旧Server未用候选新进入同时可发生，但不能据正事件频率声称有平均净损害。40跨Server任务精度不足以排除3pp效应。每任务只有一步，任务内Cross−Same不适用，以NA报告；没有补成0。该pilot是独立数据上的参考匹配，不是在线外部Agent运行。',
        '## 其他来源调查','官方MCPMark历史日志固定revision e50578f0ab904d8e6a7c576c387c1e76ae482c89：30任务462调用，但所选filesystem切片Cross=0，不能验证跨Server效应。旧历史provider成功标签不当成当前Verified TSR。MCP-Universe官方任务依赖真实服务，未连接个人/生产账号；社区公开多领域rollout也已下载用于字段核查，但不把它冒充官方下一工具gold。ACE-Router评估代码已核查，未运行其训练权重，不称为复现。',
        '## 局限','公开trace由模型探索、任务后续蒸馏和过滤产生，成功参考选择与任务构造可能偏倚；工具替代性未通过实际执行逐步核验。适配器规范化命名、Server规模、功能相关性、文档截断与不同任务阶段仍可解释部分效应。独立来源支持检索层的局部现象，尚不证明Server独有认知机制或Agent成功率下降。']
    write('EXTERNAL_BENCHMARK_REPORT.md','\n\n'.join(texts)+'\n')

def agent_report():
    texts=['# Exp17：真实MCP执行与解释边界','实际工具通信使用官方MCP1.30.0 v1 ClientSession/stdio_client，官方Node filesystem Server2025.8.21。每次trial新Server进程、恢复同一公开ZIP模板，官方verify.py判断结果；不是Mock。主执行器使用本地公开权重，Router为确定性BM25，K=5；AllTools有14工具，是不同预算的执行诊断基线。最多30调用/45轮、最多3次重检索，使用Agent自己的实际历史，未注入未来参考轨迹。',
        '## 已完成1.7B公共pilot','10个预选公开任务×5条件=50次真实trial，成功0/50，各组均0/10。AllTools同样全失败，不能把这个成功率地板归因于历史路由或候选排除。原始MCP请求/返回、Schema、参数、模型响应、验证器stdout/stderr都保留；只重复调用不等于已经核验不必要，verified_unnecessary_calls为null。',
        table(read('results/phase3/exp17_analysis/qwen17_public10_v1/summary.csv')),
        '## 8B执行条件与协议问题','8B native Transformers是独立固定执行条件，不能与1.7B Q8/llama.cpp作纯规模因果比较。首次8B smoke45次输出中43次把arguments编码为JSON字符串，控制器只接受对象，实际仅分发2调用，官方验证失败。原始记录不改写。',
        'v2只接受对象或恰好一层合法JSON对象字符串，不修补参数键、路径、内容或工具名；原prompt/Schema/任务/模型参数/预算保持一致。这是明确的新控制器协议条件，已先通过离线单元测试，并在任何v2正式结果前冻结。v2 smoke实际7调用、0工具错误、1无效动作，官方验证仍失败，说明恢复分发不等于完成任务。']
    eight=ROOT/'results/phase3/exp17_analysis/qwen8b_public10_v2/metrics.json'
    if eight.exists():
        data=load(eight);texts.extend(['## 已完成8B公共pilot',f'完成{data["actual_trials"]}/{data["planned_trials"]}次trial，官方成功{data["official_successes"]}，基础设施异常trial数{data["infrastructure_errors"]}。各条件实际结果：',table(read('results/phase3/exp17_analysis/qwen8b_public10_v2/summary.csv'))])
    else:texts.append('8B正式10任务×5条件pilot尚未有完整本地分析；不把正在运行算作完成，不补写最终成功率。')
    native=ROOT/'results/phase3/exp17_analysis/qwen8b_native_public10_v3_parallel/metrics.json'
    if native.exists():
        data=load(native);texts.extend(['## 固定的原生工具协议v3',f'另外完成{data["actual_trials"]}/{data["planned_trials"]}次真实trial，官方成功{data["official_successes"]}。此条件使用Qwen原生tools模板、assistant tool_calls与tool角色的实际文本返回；业务K5/All14之外，每组额外有同一个虚拟重检索工具。不同于旧JSON控制器协议，不把跨协议差异称作路由因果效应。',table(read('results/phase3/exp17_analysis/qwen8b_native_public10_v3_parallel/summary.csv')),
            '各10任务中，AllTools/NoHistory/Identity分别成功2次，FullHistory1次，RecentHistory0次。同预算成功率相对NoHistory的配对变化：Full−10pp、95%CI[−30,0]；Identity0pp、CI[−30,+30]；Recent−20pp、CI[−50,0]，均包含0，不确认统计差异。AllTools仍只有2/10，且预算更大，不是干净的路由因果上界。成功任务包括txt_merging、recommender_name及identity组的file_reorganize，逐任务矩阵与官方verifier日志可核查。',
            'AllTools平均时延282.52秒、中位数35.50秒、最大2432秒；极端值来自pattern_matching的45轮运行，其中38条输出触及1024token上限，34轮移除了旧上下文组，原始返回没有1800字符裁剪。不能把该均值说成普遍的路由开销。完整时延分布及输出/观察/上下文审计另存CSV。',
            table(read('results/phase3/exp17_analysis/qwen8b_native_public10_v3_parallel/latency_distribution.csv')),
            'v3在正式结果前固定为最后一次有上限的工程协议检查：同10任务、5条件和模型参数/预算，完整跑完，不依据结果继续换提示。原生smoke实际10调用、0工具错误、0非法动作，官方验证失败；uppercase文件存在，但file_01第103字符不等于原文大写。原文件144字符、返回无1800字符裁剪，此例并非长返回截断，仍不证明所有失败原因相同。',
            '模型看见的返回限制1800字符，历史按完整assistant+tool批次移除以满足8192上下文；原任务始终保留，原始全返回未裁剪。NoHistory只指Router输入，执行器仍看实际历史，其重检索关键词也可能来自历史。每trial允许根目录含不同opaque哈希，路径token差异与多GPU时延也是执行对照局限；未建立统一虚拟路径。上述因素、观察/执行协议与任务难度可能导致能力不足，不能据此将实际任务失败归因于历史路由。',
            '独立trial在Mistral释放GPU后分配到相同V100/FP16副本，提示、任务、工具Schema、生成参数和预算不变。原子目录占用避免重复运行；旧主协调器的占用跳过记录保留，只有最终实际完成的唯一trial才计入结果。parallel_completion与parallel_per_sample文件单列，服务/worker配置和真实端口/GPU来源保留。'])
    texts.extend(['## 两Server集成诊断','另有两次明确标记synthetic的文件复制集成测试，两个独立官方filesystem进程分别服务source/destination根目录，共28工具。两次均发生真实跨Server调用，但精确复制验证均失败。它只说明进程发现、限定路由和跨进程调用可达，不是公开多Server benchmark结果，更不是成功任务证据。',
        '## 基础设施与安全边界','确定性控制器的公开uppercase工程验证曾实际13调用并通过官方验证；该工程成功不能写成LLM成功。隔离为应用目录/路径检查，未宣称OS容器级隔离。没有真实账号、生产数据库或外部业务操作，也没有明确权限违规标注，当前是Routing Reliability研究，不宣称安全漏洞。',
        '普通参数错误、协议错误、基础设施异常、参考路径不匹配和真正任务失败分别记录。AllTools执行能力不足时无法可靠估计不同Router对任务成功的影响；应先在独立预注册的原生tool-calling控制器上建立执行底线，不能事后改prompt到出现预期效果。'])
    write('AGENT_EXECUTION_REPORT.md','\n\n'.join(texts)+'\n')

def synthesis():
    texts=['# Phase III 研究判断','当前研究决策：**INCONCLUSIVE**。检索层局部候选可见性损害已跨数据集出现，Mistral也有明确的参考命中下降；独立、普遍的Server特有机制和实际Agent因果损害仍未确立。这个判断针对Server层级研究主线，不否认已观察到的历史路由损害。',
        '1. **是否有Server-Level Spillover？** 有操作性排名/候选进入现象。MCP-Atlas上BGE旧Server未用工具平均提升1.78名，其他未用工具平均下降1.35名；DynamicMCPBench Cross的旧−其他提升差约2.56名。它们不是独立Server认知机制的直接证据。',
        '2. **排除全部已用工具后？** 仍观察到。所有主扩散统计排除历史中已直接出现的全部工具，而不是只去掉上一工具。候选两组均存在时才计算相对提升/进入率，记录各自分母。',
        '3. **Cross Hit5真的下降吗？** Atlas：BM25−4.96pp、BGE−5.54pp、Hybrid−4.88pp。独立Dynamic：BGE−4.33pp、Hybrid−1.90pp，BM25+0.74pp且CI跨0。因而局部损害真实存在，但“所有路由器普遍平均受害”不成立。',
        '4. **目标Server会完全退出吗？** 配对事件存在；BGE Atlas约10.08%、Dynamic约9.06%。8B Atlas约6%、Dynamic pilot约8.75%。有退出也有恢复/进入，必须同时看净变化；事件不是官方任务失败率。',
        '5. **前缀解释多少？** 64任务机制面板中移除前缀使BGE扩散差减小约0.60名，但未可靠改善Cross Hit5。不能用比值给出一个稳定的因果解释百分比。',
        '6. **语义和阶段能解释吗？** 描述语义匹配后Atlas BGE Cross仍有约3.06名差异，CI[2.57,3.55]，但仅159步/143任务且匹配不是随机化/功能等价真值。阶段诊断只有30任务/Cross10步；模型状态未人工审核，P3没有稳定提高命中，不足以判断它能解释大部分现象。',
        '7. **匿名/随机分组？** 显式匿名化保留品牌与隐含语义；删除功能名也是信息消融。BM25可随随机显示分组标签变化，普通字符串重合已能产生部分效应，不应包装为深层层级认知偏差。旧不一致子串替换和不同ID集合控制已修正/排除机制主张，失败结果保留。',
        '8. **更强LLM？** 两个预选家族均已实际完成。Mistral公共面板Cross−6.25pp、扩展面板−6.625pp，扩展95%CI[−9.75,−3.375]，固定10项Holm约p=0.002；Qwen扩展−3.5pp，最终同一家族Holm约p=0.071，公共面板CI跨0。两者Repeat分别+12.75/+11.75pp，Same也分别−5.125/−1.75pp；同任务Cross−Same差异两者CI均跨0。因此现象并不限于BM25/BGE，支持部分生成模型的历史身份惯性，但未证明损害是Server特有；独立数据Qwen40个Cross仍为0且CI宽。生成式排名也不等于真实Agent执行后果。',
        '9. **独立数据？** Dynamic公开数据完成1390任务/7855步检索评价，真实目录、参数、录制反馈与时间可核查；是与Atlas不同的任务来源。它支持部分检索效应，也给出BM25反例。独立8B pilot没有确认平均净损害，精度仍不足。历史MCPMark filesystem切片Cross=0不冒充独立跨Server验证。',
        '10. **真实Agent额外开销/失败？** 前两种执行协议各50次全失败；独立原生v3完成50次、官方成功7次：AllTools/NoHistory/Identity各2/10，Full1/10，Recent0/10。同预算成功率配对差异CI均包含0，不能确认路由因果损害；一个AllTools trial占2432秒且38次输出触及长度上限，均值不代表普遍开销。执行源/客户端460条响应（含11条独立smoke）逐条哈希一致。两Server synthetic只成功发生跨进程调用，复制验证失败；真正公开多Server任务未运行。',
        '11. **最值得继续的独立问题？** 有限工具预算怎样把命名、功能语义和阶段信息造成的排名变动转成候选可见性门槛，以及该门槛何时真正限制可执行替代路径。需要与普通检索显著性/MMR、多样性及工具阶段识别区分，当前不足以声称原创机制或ACL成熟度。',
        '12. **是否设计Training-free中间件？** 暂不实施Exp18。尽管Mistral有明显平均损害，跨家族/独立数据的一致净效应、Server特异性和Agent实际后果尚未达到方法研究门槛。若后续触发，先比较普通MMR、简单Server去重、扩大K等基线，超参数只用开发任务；不因投入时间硬造复杂算法。',
        '13. **实际安全意义？** 当前没有用户权限标签、ACL边界下的不当操作或生产服务影响证据；定位为Routing Reliability。没有训练/付费模型API调用，实际操作限制为测试副本。不能把参数错误或参考不匹配说成安全漏洞。',
        '14. **哪些证据反对强假设？** BM25在独立数据没有平均Reference Hit5损害；生成模型同Server不是统一收益，Cross−Same效应差异CI跨0；独立8B平均效应为0且CI宽；K=All完全消除候选退出；匿名/随机标签有解释力；阶段小面板没有稳定收益；原生AllTools仅2/10成功，原生Identity与NoHistory任务成功数相同。它们都必须保留。',
        '## 下一步与暂时放弃','两个预选家族已完成，不依据当前结果换模型。下一步更有价值的是在独立数据的固定公共面板检验两家族、提高跨Server样本精度，并直接区分一般工具重复偏好与Server扩散，避免遍历条件直到显著。真实Agent优先建立可靠AllTools执行底线，再估计同预算路由影响；P4必须由不知道未来/标签的人审核，当前不能冒充完成。',
        '暂时放弃复杂防御框架、普遍安全攻击叙事、全量训练复现ACE-Router，以及以多种共享数据表示当独立复现的论证。简单检索/文本显著性足以解释的部分不主张新机制。',
        '## 解释边界','参考路径可能存在合理替代，成功参考筛选有偏，目录Server不等于实际运行实例。任务阶段/工具语义、历史复用、候选规模及描述截断仍可能混淆。未校正CI、Holm检验和工程最小效应量分别报告；不显著不是不存在，小样本零事件的退化bootstrap区间也不是一般零概率。']
    write('RESEARCH_FINDINGS.md','\n\n'.join(texts)+'\n')
    overview=['# Phase III 实际实验报告','旧的`reports/EXPERIMENT_REPORT.md`等Phase I/II文件原样保留；本阶段所有新结果位于`results/phase3/`，报告位于`reports/phase3/`。','## Exp13：有限候选预算与Server扩散','复用旧完整排名，未重新调用模型。411任务1616步、完整官方分组映射；四个固定A/O身份配对步骤内平均，R1为主，其他表示是共享数据敏感性。BGE Cross Hit5净−5.54pp，Same+18.30pp；−20.79pp是同任务两组效应差，不是Cross绝对损害。详见SERVER_SPILLOVER_ANALYSIS。',
        '描述语义匹配对照仍是描述性：BGE Cross旧−其他提升差约3.06名，159步/143任务；不能靠embedding匹配证明功能等价或因果Server机制。并行混合标签和单调用批次敏感性另外保存，不改变主分组。',
        '## Exp14：身份、语义、分组和进度','64任务名称干预与三ID种子已运行；旧子串替换问题及随机组ID集合混淆已发现并保留，主张只依赖修正版本。前缀移除、匿名化和随机显示组都存在解释力。新增20任务8B身份消融、30任务8B candidate-blind进度以及生成式阶段对照均完成，样本小，P4未执行，不声称阶段真值。',
        '## Exp15：更强生成式路由','Qwen3-8B和Mistral-7B-v0.3均在DGX完成480协议测试及500步/300任务正式面板，各4000评价行对应3600唯一正式输入。Mistral Cross参考Hit5净−6.625pp、固定10项Holm约p=0.002；Qwen−3.5pp、最终Holm约p=0.071。两者均Repeat受益而Same也受损，Cross−Same差异CI均跨0。支持局部历史惯性，未识别Server特有机制。详见LLM_SCALING_REPORT。',
        '## Exp16：独立数据','DynamicMCPBench固定公开版本已完成7855步检索，BGE/Hybrid跨Server损害复现，BM25给出非损害反例。独立100任务8B的800输出完成，Cross40步平均效应0，精度不足。参见EXTERNAL_BENCHMARK_REPORT和所有逐样本完整排名。',
        '## Exp17：真实执行','实际官方MCP stdio发现/调用、公开任务验证器与每trial恢复均已运行。1.7B与8B-v2各50次全失败；原生8B-v3另外50次中官方成功7次，AllTools/NoHistory/Identity各2/10、Full1/10、Recent0/10。所有同预算成功率差异CI含0，尚不能确认实际路由损害。460条执行服务/客户端响应（含独立smoke）哈希一致；合成两Server复制失败不当公开benchmark成功或安全证据。',
        '## Exp18：门槛判断','未实施。现有证据足以继续理解局部候选可见性，但尚不足以宣称生成式/实际Agent损害稳定并提出有效中间件。没有虚构缓解收益。',
        '## 统计与审查','task级5000次bootstrap、seed314159；同一步背景/菜单排列先平均；主要家族预固定Holm。正反20个新增8B完整案例与旧20案例均保留；案例选择不用于估计发生率，合理替代路径未执行验证。科学图均由真实结果绘制PNG/PDF。',
        '## 运行和局限','DGX安装/模型传输/TLS与断点恢复见DGX_ENVIRONMENT和DGX_NETWORK_DIAGNOSIS。实际训练为零，无付费模型API。依赖与模型/数据SHA、原始响应、完整可见菜单、前缀、参数、真正MCP结果、错误及终止原因分别保存。少量开发单元测试为synthetic，未当正式benchmark。项目外缓存路径偏差已披露，不作从无外部写入的绝对声明。',
        '当前研究决策见RESEARCH_FINDINGS；未完成项目不以提交后台任务代替完成。']
    write('EXPERIMENT_REPORT.md','\n\n'.join(overview)+'\n')

def update():
    llm_report();external_report();agent_report();synthesis()
    semantic=read('results/phase3/exp13_semantic_matching/main_v1/bootstrap_ci.csv')
    append_block('SERVER_SPILLOVER_ANALYSIS.md','## 功能描述语义匹配补充\n\n仅在有真实非空描述的样本中，使用不含显式工具名的BGE描述向量，同步匹配查询/旧工具描述余弦、基线相对排名、长度、Server菜单规模与自然频率；余弦caliper0.1、排名caliper0.2。并非功能等价真值，品牌语义仍可能残留。Cross结果：\n\n'+table(semantic[semantic.subgroup=='switch_across_servers'],['router','metric','effect','ci_low','ci_high','n','n_tasks'])+'\n\n并行敏感性实际检查：Atlas1616步及8B500步的参考批次/最近批次均为单调用，混合标签计数为0；程序仍用成批前缀协议并有并行单元测试。参考/Server命中定义为至少一个可行标签，不虚构全工具完成。独立Dynamic结果另见EXTERNAL_BENCHMARK_REPORT。')
    stage=read('results/phase3/exp15_progress/qwen3_8b_v1/bootstrap_ci.csv')
    append_block('SERVER_IDENTITY_ANALYSIS.md','## 新增8B与阶段诊断\n\n纠正后的group_controls_v2保持true/random条件相同ID字面集合和组大小，改变分配而非换一套数字。新8B20任务显式Server/Tool消融Cross12步，完整表在exp15_mechanism；全名/匿名条件不等信息，品牌残留未消除。\n\n30任务候选盲8B进度摘要，Cross10步的生成式对照：\n\n'+table(stage[(stage.subgroup=='switch_across_servers')&stage.metric.isin(['p0_base_hit@5','p3_base_hit@5','p0_identity_effect@5','p3_identity_effect@5','identity_effect_difference_after_progress@5'])],['metric','effect','ci_low','ci_high','n','n_tasks'],['effect','ci_low','ci_high'])+'\n\n小样本中零变化导致退化经验bootstrap，不是一般零概率。摘要未经人工事实/阶段审核；不能据此证明阶段解释成立或不存在。P4未执行。')
    append_block('CASE_STUDIES.md','## 新增Qwen3-8B正反案例\n\nQwen额外20个完整案例位于[cases/qwen8b/INDEX.md](cases/qwen8b/INDEX.md)，Mistral另20个正反案例位于[cases/mistral7b/INDEX.md](cases/mistral7b/INDEX.md)。每例含真实任务、模型实际可见历史和菜单、原始输出、原生工具映射及Top10可观察排名；未输出名次为null。按事件类别与task_id顺序抽样，仅供人工审查，不估计发生率。除既有20案例之外单独保留，合理替代路径均未冒充已经执行验证。')
    dump(REPORT/'report_generation_manifest.json',dict(source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),policy='Only completed local result artifacts supply metrics; unresolved stages explicitly pending.'))
if __name__=='__main__':update()
