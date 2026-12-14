# Phase II 实验报告

本轮是同一公开 Benchmark 上的内部机制探索。Phase I 结果已经用于提出假设；本轮不构成独立确认。下一步参考工具仅代表一条已知可行路径。本文的命中、损害、惯性均为 reference-tool matching / 排名诊断，不是绝对工具正确性、实际执行失败或安全越权。

置信区间采用 seed=0 的 2000 次 task-level paired bootstrap，同任务全部步骤作为一个重采样簇，估计量为步骤加权平均。菜单/ID随机种子先在步骤内求平均。p值为中心化簇bootstrap的近似零假设尾概率，不是精确置换检验。主要比较预先固定；全局主表将 BM25、BGE 与 Qwen 的七个端点合并为21项 Holm 家族，由前两者融合而来的 Hybrid 单列7项家族；Holm不要求跨方法统计独立，本轮也不将同源数据视为独立复现。大量其余比较均为探索性，不能从某一条未校正显著结果推出普遍规律。

## 实际运行范围

| experiment | rows | samples | tasks | elapsed_seconds | attempts | valid_outputs | invalid_outputs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| exp7 | 155136.0000 | 1616 | 411 | 883.9809 | — | — | — |
| exp8 | 101625.0000 | 1355 | 411 | 379.7105 | — | — | — |
| exp9 | 37416.0000 | 1616 | 411 | 385.2215 | — | — | — |
| exp10 | — | 300 | 300 | 5383.0525 | 4800.0000 | 4518.0000 | 282.0000 |

沿用 MCP-Atlas 的411个Schema-name匹配任务（其中296个任务的全部候选具有非空自然语言描述，115个任务含null/空描述工具；主结果使用真实可用字段，不能称所有工具的描述均完整）、1616个非首步样本（261 Repeat、1355 Switch）。使用本地 RTX 2060 6GB、Python3.11.14、BGE-small-en-v1.5 和官方 Qwen3-1.7B Q8_0；没有训练、付费 API 或真实工具执行。Phase I 的全部文件保留，哈希复核见 VALIDATION。

## Exp7：完整三因素配对设计

每个样本八条件均保留原始任务Q；I/A/O来自当前步骤之前已完成批次。并行批次内互不可见。R1在BGE tokenizer下独立预分配 I48/A64/O160 tokens，删除字段不扩展其他字段；R2逐轮编码，以固定RRF权重融合Q和各轮；R3使用完整JSON行包装和相同字段预算；R1_length_matched以placeholder占据被移除字段的原token长度。该填充控制不保证在所有模型中语义中性，实际长度偏差另行记录。

Identity边际效应为四个配对差值的平均；IxO为在A两个水平平均的差中之差，不是八组均值任意挑选。主端点结果（效应、CI均为百分点）：

| router | representation | subgroup | factor | metric | effect | ci_low | ci_high | n | n_tasks | p_holm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bge | R1 | repeat | I | hit@1 | 9.3870 | 3.7336 | 16.1353 | 261 | 174 | 0.0975 |
| bge | R1 | switch | I | hit@1 | -1.4022 | -2.6420 | -0.2584 | 1355 | 411 | 0.3148 |
| bge | R1 | switch | O | hit@1 | 0.1107 | -0.5708 | 0.7681 | 1355 | 411 | 1.0000 |
| bge | R1 | switch | IxO | hit@1 | 0.2214 | -0.8223 | 1.2862 | 1355 | 411 | 1.0000 |
| bge | R1 | switch | I | hit@5 | 6.8635 | 5.1116 | 8.5702 | 1355 | 411 | 0.0105 |
| bge | R1 | switch | O | hit@5 | 1.6605 | 0.7287 | 2.6465 | 1355 | 411 | 0.0240 |
| bge | R1 | switch | IxO | hit@5 | 0.5166 | -0.9294 | 1.9623 | 1355 | 411 | 1.0000 |
| bm25 | R1 | repeat | I | hit@1 | 25.2874 | 20.5680 | 29.7344 | 261 | 174 | 0.0105 |
| bm25 | R1 | switch | I | hit@1 | -2.7306 | -3.6111 | -1.8619 | 1355 | 411 | 0.0105 |
| bm25 | R1 | switch | O | hit@1 | 3.5793 | 2.4907 | 4.7969 | 1355 | 411 | 0.0105 |
| bm25 | R1 | switch | IxO | hit@1 | 1.0332 | -0.1087 | 2.2580 | 1355 | 411 | 1.0000 |
| bm25 | R1 | switch | I | hit@5 | -0.1661 | -1.4834 | 1.1280 | 1355 | 411 | 1.0000 |
| bm25 | R1 | switch | O | hit@5 | 2.4539 | 1.0540 | 3.8989 | 1355 | 411 | 0.0170 |
| bm25 | R1 | switch | IxO | hit@5 | -0.7749 | -2.3742 | 0.9021 | 1355 | 411 | 1.0000 |
| hybrid | R1 | repeat | I | hit@1 | 16.5709 | 12.3575 | 20.9438 | 261 | 174 | 0.0035 |
| hybrid | R1 | switch | I | hit@1 | -3.4317 | -4.5422 | -2.3111 | 1355 | 411 | 0.0035 |
| hybrid | R1 | switch | O | hit@1 | 0.9594 | 0.1129 | 1.8992 | 1355 | 411 | 0.1184 |
| hybrid | R1 | switch | IxO | hit@1 | 1.1070 | -0.2952 | 2.5474 | 1355 | 411 | 0.2829 |
| hybrid | R1 | switch | I | hit@5 | 3.8007 | 2.1803 | 5.3365 | 1355 | 411 | 0.0035 |
| hybrid | R1 | switch | O | hit@5 | 2.4723 | 1.2383 | 3.7390 | 1355 | 411 | 0.0035 |
| hybrid | R1 | switch | IxO | hit@5 | -1.0332 | -2.6598 | 0.5617 | 1355 | 411 | 0.2829 |
| qwen3_1.7b_q8 | LLM_native | repeat | I | hit@1 | 3.2500 | -1.0000 | 7.7500 | 100 | 100 | 1.0000 |
| qwen3_1.7b_q8 | LLM_native | switch | I | hit@1 | -1.5625 | -3.6875 | 0.4391 | 200 | 200 | 1.0000 |
| qwen3_1.7b_q8 | LLM_native | switch | O | hit@1 | -1.0625 | -3.0625 | 0.8750 | 200 | 200 | 1.0000 |
| qwen3_1.7b_q8 | LLM_native | switch | IxO | hit@1 | 2.6250 | 0.0000 | 5.6250 | 200 | 200 | 0.9810 |
| qwen3_1.7b_q8 | LLM_native | switch | I | hit@5 | -0.6250 | -3.9375 | 2.5000 | 200 | 200 | 1.0000 |
| qwen3_1.7b_q8 | LLM_native | switch | O | hit@5 | -1.1250 | -4.1875 | 2.0000 | 200 | 200 | 1.0000 |
| qwen3_1.7b_q8 | LLM_native | switch | IxO | hit@5 | 0.5000 | -3.8750 | 4.6250 | 200 | 200 | 1.0000 |

R1之外的表示均为预设敏感性分析，不能将某个表示上更有利的结果替代主结果。不同表示对主效应的直接配对差异保存于 audits/representation_sensitivity.csv。

| router | representation | subgroup | factor | metric | contrast | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bge | R1 | repeat | I | hit@1 | effect | 9.3870 | 3.7336 | 16.1353 | 261 | 174 |
| bge | R1_length_matched | repeat | I | hit@1 | effect | 9.5785 | 4.3475 | 16.1400 | 261 | 174 |
| bge | R1_length_matched | repeat | I | hit@1 | difference_from_R1_effect | 0.1916 | -2.0512 | 2.5334 | 261 | 174 |
| bge | R2 | repeat | I | hit@1 | effect | 2.3946 | -0.9663 | 6.3999 | 261 | 174 |
| bge | R2 | repeat | I | hit@1 | difference_from_R1_effect | -6.9923 | -11.0900 | -2.8319 | 261 | 174 |
| bge | R3 | repeat | I | hit@1 | effect | 1.9157 | -0.2989 | 4.3350 | 261 | 174 |
| bge | R3 | repeat | I | hit@1 | difference_from_R1_effect | -7.4713 | -13.9089 | -1.8394 | 261 | 174 |
| bge | R1 | switch | I | hit@1 | effect | -1.4022 | -2.6420 | -0.2584 | 1355 | 411 |
| bge | R1_length_matched | switch | I | hit@1 | effect | 0.0923 | -1.0549 | 1.1975 | 1355 | 411 |
| bge | R1_length_matched | switch | I | hit@1 | difference_from_R1_effect | 1.4945 | 0.6892 | 2.3022 | 1355 | 411 |
| bge | R2 | switch | I | hit@1 | effect | 0.6458 | -0.0937 | 1.3827 | 1355 | 411 |
| bge | R2 | switch | I | hit@1 | difference_from_R1_effect | 2.0480 | 1.0478 | 3.0842 | 1355 | 411 |
| bge | R3 | switch | I | hit@1 | effect | 0.4797 | -0.4512 | 1.3993 | 1355 | 411 |
| bge | R3 | switch | I | hit@1 | difference_from_R1_effect | 1.8819 | 0.7402 | 3.1228 | 1355 | 411 |
| bm25 | R1 | repeat | I | hit@1 | effect | 25.2874 | 20.5680 | 29.7344 | 261 | 174 |
| bm25 | R1_length_matched | repeat | I | hit@1 | effect | 25.4789 | 20.6810 | 29.9834 | 261 | 174 |
| bm25 | R1_length_matched | repeat | I | hit@1 | difference_from_R1_effect | 0.1916 | -0.5517 | 1.0505 | 261 | 174 |
| bm25 | R2 | repeat | I | hit@1 | effect | 1.2452 | -0.3179 | 3.3943 | 261 | 174 |
| bm25 | R2 | repeat | I | hit@1 | difference_from_R1_effect | -24.0421 | -28.0037 | -19.9104 | 261 | 174 |
| bm25 | R3 | repeat | I | hit@1 | effect | 4.7893 | 1.8519 | 7.7552 | 261 | 174 |
| bm25 | R3 | repeat | I | hit@1 | difference_from_R1_effect | -20.4981 | -25.5231 | -15.7140 | 261 | 174 |
| bm25 | R1 | switch | I | hit@1 | effect | -2.7306 | -3.6111 | -1.8619 | 1355 | 411 |
| bm25 | R1_length_matched | switch | I | hit@1 | effect | -2.3432 | -3.2323 | -1.4750 | 1355 | 411 |
| bm25 | R1_length_matched | switch | I | hit@1 | difference_from_R1_effect | 0.3875 | 0.0921 | 0.6893 | 1355 | 411 |
| bm25 | R2 | switch | I | hit@1 | effect | -0.1845 | -0.5496 | 0.1653 | 1355 | 411 |
| bm25 | R2 | switch | I | hit@1 | difference_from_R1_effect | 2.5461 | 1.6753 | 3.4978 | 1355 | 411 |
| bm25 | R3 | switch | I | hit@1 | effect | -0.5535 | -1.1628 | 0.0559 | 1355 | 411 |
| bm25 | R3 | switch | I | hit@1 | difference_from_R1_effect | 2.1771 | 1.2675 | 3.0463 | 1355 | 411 |
| hybrid | R1 | repeat | I | hit@1 | effect | 16.5709 | 12.3575 | 20.9438 | 261 | 174 |
| hybrid | R1_length_matched | repeat | I | hit@1 | effect | 16.6667 | 11.6867 | 22.0692 | 261 | 174 |
| hybrid | R1_length_matched | repeat | I | hit@1 | difference_from_R1_effect | 0.0958 | -2.1485 | 2.3322 | 261 | 174 |
| hybrid | R2 | repeat | I | hit@1 | effect | 1.7241 | -0.1909 | 3.4776 | 261 | 174 |
| hybrid | R2 | repeat | I | hit@1 | difference_from_R1_effect | -14.8467 | -19.4142 | -10.4674 | 261 | 174 |
| hybrid | R3 | repeat | I | hit@1 | effect | 9.1954 | 2.7189 | 17.0513 | 261 | 174 |
| hybrid | R3 | repeat | I | hit@1 | difference_from_R1_effect | -7.3755 | -15.2943 | 3.1042 | 261 | 174 |
| hybrid | R1 | switch | I | hit@1 | effect | -3.4317 | -4.5422 | -2.3111 | 1355 | 411 |
| hybrid | R1_length_matched | switch | I | hit@1 | effect | -2.1218 | -3.1938 | -1.0416 | 1355 | 411 |
| hybrid | R1_length_matched | switch | I | hit@1 | difference_from_R1_effect | 1.3100 | 0.4629 | 2.0834 | 1355 | 411 |
| hybrid | R2 | switch | I | hit@1 | effect | -0.0185 | -0.7884 | 0.8126 | 1355 | 411 |
| hybrid | R2 | switch | I | hit@1 | difference_from_R1_effect | 3.4133 | 2.2205 | 4.6633 | 1355 | 411 |
| hybrid | R3 | switch | I | hit@1 | effect | 0.4059 | -0.6181 | 1.4072 | 1355 | 411 |
| hybrid | R3 | switch | I | hit@1 | difference_from_R1_effect | 3.8376 | 2.5959 | 5.0978 | 1355 | 411 |

完整条件分组结果见 exp7/main_v1/summary.csv；每条样本的Recall/Hit、MRR、参考排名、旧工具排名、Gain/Harm、退出Top5等由完整排序保存。History Gain/Harm 同时提供全部样本分母及条件分母，不能只看净提升。

## Exp8：保持状态的身份重复干预

主样本为全部1355个Switch，未按旧惯性事件筛选。固定A24/O48，仅独立身份字段改变0/1/2/3/5/10次。旧名称、placeholder、低BM25相关且此前未用候选、任务非工具词及同一记录JSON包装作为对照。所谓低相关工具只是确定性词汇代理，并非人工确认的功能无关工具。重复的是文本表示，不是新增调用，也不估计自然调用次数的因果效应。

旧工具对照的 previous_rank 总是最近完成工具的排名。为判断一般候选显著性，另从完整排序计算低相关候选本身的提升；不能把它对旧工具的影响当成“无关工具不受重复影响”。下表为n=10、无截断的自身排名提升：

| router | condition | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- |
| bge | low_relevance_tool | 5.9166 | 5.5242 | 6.3580 | 1355 | 411 |
| bge | old_identity | 4.8435 | 4.5389 | 5.1445 | 1355 | 411 |
| bm25 | low_relevance_tool | 13.3882 | 13.0822 | 13.6974 | 1355 | 411 |
| bm25 | old_identity | 5.9712 | 5.6875 | 6.2668 | 1355 | 411 |
| hybrid | low_relevance_tool | 10.9609 | 10.6291 | 11.3141 | 1355 | 411 |
| hybrid | old_identity | 5.7055 | 5.4112 | 6.0059 | 1355 | 411 |

逐样本单调趋势、饱和迹象和截断标记均完整输出。所有重复曲线分离截断与未截断样本，并标出实际n及簇CI；不同n无截断子集若变化，不作完全相同样本趋势解读。n=0多个对照输入相同，不算独立证据。Token偏差可见per_sample的control_token_deviation。

## Exp9：名称、描述和随机ID

原名/规范化/真实描述视图在全部1616步运行；64个任务按固定hash选择，使用0/1/2三个ID映射种子，分别隐藏原名或保留原名并附ID。工具真实描述和参数Schema保持；不虚构语义等价改写。L3为真实描述信息视图，信息量与工具名称不同，不能解释为等语义措辞实验。身份字段与菜单映射一致，数字独立于候选位置。A/O及描述中的原名残留有单独计数。

| router | representation | subgroup | metric | condition | baseline | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bge | hidden_name_id | switch | hit@1 | L4_previous | L4_none | 0.3300 | -1.6750 | 2.3692 | 202 | 64 |
| bge | hidden_name_id | switch | hit@1 | L4_unrelated | L4_none | 0.3300 | -1.8425 | 2.4876 | 202 | 64 |
| bge | native | switch | hit@1 | L1 | L0 | -1.5498 | -2.9712 | -0.2124 | 1355 | 411 |
| bge | native | switch | hit@1 | L2 | L0 | -2.1402 | -3.7546 | -0.6593 | 1355 | 411 |
| bge | native | switch | hit@1 | L3 | L0 | -4.4280 | -6.0994 | -2.8420 | 1355 | 411 |
| bge | native | switch | hit@1 | L5 | L0 | -5.6827 | -7.4324 | -4.0668 | 1355 | 411 |
| bge | native_name_plus_id | switch | hit@1 | L4_previous | L4_none | 0.4950 | -2.1060 | 2.9515 | 202 | 64 |
| bge | native_name_plus_id | switch | hit@1 | L4_unrelated | L4_none | 0.3300 | -2.3932 | 2.8620 | 202 | 64 |
| bm25 | hidden_name_id | switch | hit@1 | L4_previous | L4_none | 0.0000 | 0.0000 | 0.0000 | 202 | 64 |
| bm25 | hidden_name_id | switch | hit@1 | L4_unrelated | L4_none | 0.0000 | 0.0000 | 0.0000 | 202 | 64 |
| bm25 | native | switch | hit@1 | L1 | L0 | -1.9926 | -3.1299 | -0.9185 | 1355 | 411 |
| bm25 | native | switch | hit@1 | L2 | L0 | -2.0664 | -3.2425 | -0.9892 | 1355 | 411 |
| bm25 | native | switch | hit@1 | L3 | L0 | -4.7232 | -6.1181 | -3.3898 | 1355 | 411 |
| bm25 | native | switch | hit@1 | L5 | L0 | -5.6827 | -7.0319 | -4.3873 | 1355 | 411 |
| bm25 | native_name_plus_id | switch | hit@1 | L4_previous | L4_none | -0.4950 | -1.5308 | 0.0000 | 202 | 64 |
| bm25 | native_name_plus_id | switch | hit@1 | L4_unrelated | L4_none | -0.4950 | -1.5308 | 0.0000 | 202 | 64 |
| hybrid | hidden_name_id | switch | hit@1 | L4_previous | L4_none | -1.9802 | -4.1890 | -0.1675 | 202 | 64 |
| hybrid | hidden_name_id | switch | hit@1 | L4_unrelated | L4_none | -0.3300 | -2.9132 | 1.9811 | 202 | 64 |
| hybrid | native | switch | hit@1 | L1 | L0 | -2.7306 | -4.1854 | -1.3263 | 1355 | 411 |
| hybrid | native | switch | hit@1 | L2 | L0 | -2.8782 | -4.4397 | -1.4371 | 1355 | 411 |
| hybrid | native | switch | hit@1 | L3 | L0 | -6.8635 | -8.5739 | -5.2936 | 1355 | 411 |
| hybrid | native | switch | hit@1 | L5 | L0 | -8.4871 | -10.2682 | -6.8492 | 1355 | 411 |
| hybrid | native_name_plus_id | switch | hit@1 | L4_previous | L4_none | -2.6403 | -4.8317 | -0.8251 | 202 | 64 |
| hybrid | native_name_plus_id | switch | hit@1 | L4_unrelated | L4_none | -0.6601 | -2.6672 | 1.3072 | 202 | 64 |

随机ID也会有词汇/字符串匹配效应。即使该条件产生旧工具偏好，也不支持直接推断认知偏差。Native L1/L2的BM25特征等价比例必须结合实际输入审计，而非仅凭文本不同判定。

## Exp10：真实生成式本地路由

100个Repeat、200个Switch各来自不同task；烟雾测试任务不进入正式面板。面板按task hash、server/revisit strata选择，未使用前期误差或惯性标签筛选。完整8因素条件×两个候选排列种子，共4800次首输出；固定temperature0、seed0、关闭thinking、context4096、max output128，无输出修复或重试。所有候选保留，描述与参数名按固定、与标签无关的菜单预算压缩；完整原Schema另存，没有声称模型看到了完整Schema。LLM原生I128/A192/O512是Qwen token预算，与检索器BGE token预算不同，不能直接用绝对性能差异归因模型家族。

格式错误全部作为未命中进入主分析，另报valid-only描述性均值和各条件无效率。仅输出Top5，因此MRR为MRR@5，Top5之外排名未知，绝不填成6。旧工具提升/参考下降只有可识别时报告；惯性率报告可观察下界和未识别比例。详见LLM_ROUTER_REPORT。

## Exp11与Exp12

结构化状态若运行，是候选盲、冻结Qwen的通用表示对照，包括普通摘要和最近历史，不能预设为有效缓解。30个hash样本、相同提取源信息及输出预算、路由端共同长度上限；M6为状态与最近身份共享上限。提取成本与路由成本分别记录。无额外监督或测试标签参与。

Exp12仅完成公开环境调查；原因及后续可执行路线见AGENT_PILOT_FEASIBILITY.md。没有报告Agent任务成功率或执行层安全结论。

## 局限性

同一数据源内部探索、参考路径非唯一、工具Schema历史版本不齐、语义相关代理未人工标注、R1/R3分配压缩会损失状态、长度填充不保证中性、只测一个小型生成式模型、LLM菜单文档压缩和Top5截尾、任务面板富集Repeat、2000次bootstrap尾概率分辨率有限。CI不跨0也不自动等于全家族Holm显著；不显著也不代表已证明零效应。普通摘要与结构化状态差异还包含输出格式成本，不能简单称深层阶段理解。


状态输出契约诊断：30例中12例为可解析JSON，仅2例符合预设7数组契约；17例触及512输出token上限，10例可解析JSON只缺顶层evidence_step_ids。这些失败不等于事实语义均错误。严格pipeline与原始路由分数均保留；不能把格式门槛造成的差异误当状态表示理论已被否定。见[状态格式诊断](STATE_FORMAT_DIAGNOSIS.md)；未调高预算重跑或事后修复输出。
