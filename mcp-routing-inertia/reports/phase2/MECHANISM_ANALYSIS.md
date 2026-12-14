# 机制分析

本轮是同一公开 Benchmark 上的内部机制探索。Phase I 结果已经用于提出假设；本轮不构成独立确认。下一步参考工具仅代表一条已知可行路径。本文的命中、损害、惯性均为 reference-tool matching / 排名诊断，不是绝对工具正确性、实际执行失败或安全越权。

置信区间采用 seed=0 的 2000 次 task-level paired bootstrap，同任务全部步骤作为一个重采样簇，估计量为步骤加权平均。菜单/ID随机种子先在步骤内求平均。p值为中心化簇bootstrap的近似零假设尾概率，不是精确置换检验。主要比较预先固定；全局主表将 BM25、BGE 与 Qwen 的七个端点合并为21项 Holm 家族，由前两者融合而来的 Hybrid 单列7项家族；Holm不要求跨方法统计独立，本轮也不将同源数据视为独立复现。大量其余比较均为探索性，不能从某一条未校正显著结果推出普遍规律。

## 身份和状态的独立作用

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

I是显式身份字段干预，A/O可能自然包含原名或功能线索。I的边际效应与“彻底去除身份”的效应不同。O增加真实先前反馈，并不等于已证明模型理解阶段；它也可能改变词汇覆盖和问题答案位置。IxO若CI较宽或校正后不显著，不应称Observation抵消身份偏差的证据。

## 表示和长度控制

| router | representation | subgroup | factor | metric | contrast | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bge | R1_length_matched | switch | I | hit@1 | difference_from_R1_effect | 1.4945 | 0.6892 | 2.3022 | 1355 | 411 |
| bge | R2 | switch | I | hit@1 | difference_from_R1_effect | 2.0480 | 1.0478 | 3.0842 | 1355 | 411 |
| bge | R3 | switch | I | hit@1 | difference_from_R1_effect | 1.8819 | 0.7402 | 3.1228 | 1355 | 411 |
| bge | R1_length_matched | switch | O | hit@1 | difference_from_R1_effect | 0.3506 | -0.4137 | 1.1178 | 1355 | 411 |
| bge | R2 | switch | O | hit@1 | difference_from_R1_effect | -0.2768 | -0.9566 | 0.4129 | 1355 | 411 |
| bge | R3 | switch | O | hit@1 | difference_from_R1_effect | -0.4797 | -1.2414 | 0.2349 | 1355 | 411 |
| bge | R1_length_matched | switch | IxO | hit@1 | difference_from_R1_effect | -0.9225 | -2.1709 | 0.3371 | 1355 | 411 |
| bge | R2 | switch | IxO | hit@1 | difference_from_R1_effect | -0.4797 | -1.5373 | 0.6024 | 1355 | 411 |
| bge | R3 | switch | IxO | hit@1 | difference_from_R1_effect | -0.5166 | -1.8241 | 0.7559 | 1355 | 411 |
| bm25 | R1_length_matched | switch | I | hit@1 | difference_from_R1_effect | 0.3875 | 0.0921 | 0.6893 | 1355 | 411 |
| bm25 | R2 | switch | I | hit@1 | difference_from_R1_effect | 2.5461 | 1.6753 | 3.4978 | 1355 | 411 |
| bm25 | R3 | switch | I | hit@1 | difference_from_R1_effect | 2.1771 | 1.2675 | 3.0463 | 1355 | 411 |
| bm25 | R1_length_matched | switch | O | hit@1 | difference_from_R1_effect | 0.4244 | 0.1514 | 0.7070 | 1355 | 411 |
| bm25 | R2 | switch | O | hit@1 | difference_from_R1_effect | -2.4723 | -3.6935 | -1.2841 | 1355 | 411 |
| bm25 | R3 | switch | O | hit@1 | difference_from_R1_effect | -0.9594 | -1.9345 | -0.0383 | 1355 | 411 |
| bm25 | R1_length_matched | switch | IxO | hit@1 | difference_from_R1_effect | -0.7011 | -1.1906 | -0.2194 | 1355 | 411 |
| bm25 | R2 | switch | IxO | hit@1 | difference_from_R1_effect | -1.3284 | -2.6065 | -0.1090 | 1355 | 411 |
| bm25 | R3 | switch | IxO | hit@1 | difference_from_R1_effect | -1.6974 | -2.9589 | -0.4079 | 1355 | 411 |
| hybrid | R1_length_matched | switch | I | hit@1 | difference_from_R1_effect | 1.3100 | 0.4629 | 2.0834 | 1355 | 411 |
| hybrid | R2 | switch | I | hit@1 | difference_from_R1_effect | 3.4133 | 2.2205 | 4.6633 | 1355 | 411 |
| hybrid | R3 | switch | I | hit@1 | difference_from_R1_effect | 3.8376 | 2.5959 | 5.0978 | 1355 | 411 |
| hybrid | R1_length_matched | switch | O | hit@1 | difference_from_R1_effect | 0.0554 | -0.6293 | 0.7530 | 1355 | 411 |
| hybrid | R2 | switch | O | hit@1 | difference_from_R1_effect | -0.9041 | -1.9558 | 0.0185 | 1355 | 411 |
| hybrid | R3 | switch | O | hit@1 | difference_from_R1_effect | -0.7380 | -1.7987 | 0.3252 | 1355 | 411 |
| hybrid | R1_length_matched | switch | IxO | hit@1 | difference_from_R1_effect | -0.9963 | -2.3532 | 0.3619 | 1355 | 411 |
| hybrid | R2 | switch | IxO | hit@1 | difference_from_R1_effect | -0.8487 | -2.3705 | 0.6982 | 1355 | 411 |
| hybrid | R3 | switch | IxO | hit@1 | difference_from_R1_effect | -0.5166 | -2.3602 | 1.3488 | 1355 | 411 |

敏感性使用相同样本的效应差异；不能以某CI跨零、另一CI不跨零就断言两者不同。BGE的Identity→Switch Hit@1：R1为−1.40pp，而length-matched为+0.09pp、R2为+0.65pp、R3为+0.48pp，后三者CI均跨零；该损害不是表示无关的稳定结果。BM25由R1的−2.73pp减弱至R2的−0.18pp和R3的−0.55pp。逐轮融合改变查询数与排序融合方式，属于表示/算法联合敏感性，不是纯长度效应。结构化包装占据预算，实际保留的事实可能更少，详见逐轮保留表。placeholder本身也可能改变语义，不能把其差异全称长度因果效应。

| experiment | feature | condition1 | condition2 | equal_inputs | paired_samples | equal_fraction |
| --- | --- | --- | --- | --- | --- | --- |
| exp7 | actual_text | R1:F111 | R3:F111 | 0 | 1616 | 0.0000 |
| exp7 | bm25_features | R1:F111 | R3:F111 | 24 | 1616 | 0.0149 |
| exp7 | bge_token_ids | R1:F111 | R3:F111 | 0 | 1616 | 0.0000 |
| exp9 | actual_text | native:L1 | native:L2 | 0 | 1616 | 0.0000 |
| exp9 | bm25_features | native:L1 | native:L2 | 1521 | 1616 | 0.9412 |
| exp9 | bge_token_ids | native:L1 | native:L2 | 0 | 1616 | 0.0000 |

实际文本相同或BM25/BGE特征完全相同的比较不作独立机制证据。特征哈希相同是评分相同的充分条件，不是必要条件；不同哈希也不能证明模型表征语义不同。Native L1/L2的BM25特征在94.12%步骤相同，故这部分不是两次独立机制证据。

## 重复与普遍显著性

| router | condition | metric | effect | ci_low | ci_high | n |
| --- | --- | --- | --- | --- | --- | --- |
| bge | low_relevance_tool | intervention_promotion | 5.9166 | 5.5242 | 6.3580 | 1355 |
| bge | low_relevance_tool | intervention_exposure5 | 0.7904 | 0.7524 | 0.8277 | 1355 |
| bge | old_identity | intervention_promotion | 4.8435 | 4.5389 | 5.1445 | 1355 |
| bge | old_identity | intervention_exposure5 | 0.8620 | 0.8387 | 0.8839 | 1355 |
| bm25 | low_relevance_tool | intervention_promotion | 13.3882 | 13.0822 | 13.6974 | 1355 |
| bm25 | low_relevance_tool | intervention_exposure5 | 1.0000 | 1.0000 | 1.0000 | 1355 |
| bm25 | old_identity | intervention_promotion | 5.9712 | 5.6875 | 6.2668 | 1355 |
| bm25 | old_identity | intervention_exposure5 | 0.9978 | 0.9948 | 1.0000 | 1355 |
| hybrid | low_relevance_tool | intervention_promotion | 10.9609 | 10.6291 | 11.3141 | 1355 |
| hybrid | low_relevance_tool | intervention_exposure5 | 0.9557 | 0.9376 | 0.9724 | 1355 |
| hybrid | old_identity | intervention_promotion | 5.7055 | 5.4112 | 6.0059 | 1355 |
| hybrid | old_identity | intervention_exposure5 | 0.9823 | 0.9737 | 0.9896 | 1355 |

低相关候选自身也受到明显提升，更符合一般词汇/语义显著性解释，不能说这是历史工具特有机制。该对照只控制文本身份，A/O仍来自真实历史；低相关是原任务词汇代理，1355个步骤中96次选择恰为参考工具，不能称它们是真正无关负样本，也未事后删除。对照token偏差最大140，故另报差异≤2 token的配对子集，并用基线可提升空间归一化作探索性诊断（基线rank1无上升空间，归一化时单列为不可定义）。原始未归一化效应受基线排名影响，不能仅比较平均提升就声称哪类工具更受偏好。

## 尚不能区分的解释

名称词汇匹配、功能描述语义吸引、历史内容与阶段线索、压缩损失、菜单位置及模型格式能力可能共同作用。两次菜单排列仅缓解位置混淆，不能穷尽所有排列。匿名ID是字符串控制，不是“纯身份认知”的证明。所有排名变化仍可能涉及合理替代工具，须在独立环境中执行和验证之后才能确认实际损害。
