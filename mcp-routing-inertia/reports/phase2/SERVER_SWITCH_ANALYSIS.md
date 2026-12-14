# Server切换异质性：最值得进一步验证的线索

本轮是同一公开 Benchmark 上的内部机制探索。Phase I 结果已经用于提出假设；本轮不构成独立确认。下一步参考工具仅代表一条已知可行路径。本文的命中、损害、惯性均为 reference-tool matching / 排名诊断，不是绝对工具正确性、实际执行失败或安全越权。

置信区间采用 seed=0 的 2000 次 task-level paired bootstrap，同任务全部步骤作为一个重采样簇，估计量为步骤加权平均。菜单/ID随机种子先在步骤内求平均。p值为中心化簇bootstrap的近似零假设尾概率，不是精确置换检验。主要比较预先固定；全局主表将 BM25、BGE 与 Qwen 的七个端点合并为21项 Holm 家族，由前两者融合而来的 Hybrid 单列7项家族；Holm不要求跨方法统计独立，本轮也不将同源数据视为独立复现。大量其余比较均为探索性，不能从某一条未校正显著结果推出普遍规律。

## 主表示与生成式面板

| router | representation | subgroup | factor | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bge | R1 | switch_same_server | I | hit@1 | 2.2340 | 0.5705 | 3.8604 | 705 | 353 |
| bge | R1 | switch_across_servers | I | hit@1 | -5.3462 | -7.0984 | -3.6966 | 650 | 406 |
| bge | R1 | revisit | I | hit@1 | 4.4643 | -8.2220 | 16.3497 | 56 | 34 |
| bge | R1 | unseen | I | hit@1 | -1.6551 | -2.7991 | -0.5681 | 1299 | 411 |
| bm25 | R1 | switch_same_server | I | hit@1 | -2.1277 | -3.2203 | -1.0851 | 705 | 353 |
| bm25 | R1 | switch_across_servers | I | hit@1 | -3.3846 | -4.7113 | -2.0664 | 650 | 406 |
| bm25 | R1 | revisit | I | hit@1 | 9.3750 | 0.4232 | 18.0856 | 56 | 34 |
| bm25 | R1 | unseen | I | hit@1 | -3.2525 | -4.0667 | -2.4689 | 1299 | 411 |
| hybrid | R1 | switch_same_server | I | hit@1 | -1.2766 | -2.7651 | 0.2890 | 705 | 353 |
| hybrid | R1 | switch_across_servers | I | hit@1 | -5.7692 | -7.5153 | -4.1152 | 650 | 406 |
| hybrid | R1 | revisit | I | hit@1 | 8.0357 | 1.8510 | 15.7895 | 56 | 34 |
| hybrid | R1 | unseen | I | hit@1 | -3.9261 | -5.0276 | -2.8377 | 1299 | 411 |
| qwen3_1.7b_q8 | LLM_native | switch_same_server | I | hit@1 | -0.8413 | -3.8462 | 2.2837 | 104 | 104 |
| qwen3_1.7b_q8 | LLM_native | switch_across_servers | I | hit@1 | -2.3438 | -5.4688 | 0.5208 | 96 | 96 |
| qwen3_1.7b_q8 | LLM_native | revisit | I | hit@1 | 16.0714 | -8.9286 | 42.8571 | 7 | 7 |
| qwen3_1.7b_q8 | LLM_native | unseen | I | hit@1 | -2.2021 | -4.1451 | -0.3222 | 193 | 193 |

以上是预定义cohort的探索性分析，未加入主21端点家族，不以未校正的某项CI宣称一般规律。跨Server、同Server的步骤位置、工具语义和历史内容并不相同。Revisit数量少、CI宽，保留而不强化解释。

## 控制任务、原始Q、候选菜单与Schema的对照

| router | metric | contrast | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bge | hit@1 | across_minus_within_identity_effect_same_task | -6.8439 | -9.8122 | -4.1676 | 348 | 348 |
| bge | hit@5 | across_minus_within_identity_effect_same_task | -20.7890 | -24.2928 | -17.3515 | 348 | 348 |
| bm25 | hit@1 | across_minus_within_identity_effect_same_task | -0.5615 | -2.6689 | 1.4095 | 348 | 348 |
| bm25 | hit@5 | across_minus_within_identity_effect_same_task | -10.7064 | -13.7145 | -7.9944 | 348 | 348 |
| hybrid | hit@1 | across_minus_within_identity_effect_same_task | -3.0951 | -5.8575 | -0.4011 | 348 | 348 |
| hybrid | hit@5 | across_minus_within_identity_effect_same_task | -17.4437 | -20.7878 | -14.1618 | 348 | 348 |

此表先在每个task内分别平均同Server/跨Server步骤的I边际效应，再作差；只包含同时有两类步骤的348个任务，任务等权，区别于主表的步骤加权估计量。原始任务、候选数量与工具文档在同task中固定，但步位、函数、状态和历史长度仍不同，不能称Server切换的因果效应。

## 表示敏感性

| router | representation | subgroup | factor | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bge | R1 | switch_same_server | I | hit@1 | 2.2340 | 0.5705 | 3.8604 | 705 | 353 |
| bge | R1 | switch_across_servers | I | hit@1 | -5.3462 | -7.0984 | -3.6966 | 650 | 406 |
| bge | R1_length_matched | switch_same_server | I | hit@1 | 3.5461 | 2.0250 | 5.0735 | 705 | 353 |
| bge | R1_length_matched | switch_across_servers | I | hit@1 | -3.6538 | -5.2228 | -2.1824 | 650 | 406 |
| bge | R2 | switch_same_server | I | hit@1 | 2.7305 | 1.6150 | 3.9928 | 705 | 353 |
| bge | R2 | switch_across_servers | I | hit@1 | -1.6154 | -2.6236 | -0.7142 | 650 | 406 |
| bge | R3 | switch_same_server | I | hit@1 | 3.5816 | 2.1228 | 5.0282 | 705 | 353 |
| bge | R3 | switch_across_servers | I | hit@1 | -2.8846 | -4.2129 | -1.5740 | 650 | 406 |
| bge | R3_atomic | switch_same_server | I | hit@1 | 6.9504 | 5.0553 | 8.9807 | 705 | 353 |
| bge | R3_atomic | switch_across_servers | I | hit@1 | -5.1923 | -6.8117 | -3.6194 | 650 | 406 |

总体BGE损害在某些表示下接近零，并不等于所有场景都消失；同Server收益和跨Server损害可能相互抵消。跨五种表示仍出现同向跨Server负效应，是有限数据上的一致性；表示共享任务，不是五次独立复现。名称自带Server前缀、功能相似性、阶段内容与命名约定尚不能区分。后续应固定可见身份记录集合，分开Server前缀/函数后缀及匿名ID，并在独立Benchmark/较强本地模型验证，而非直接命名新认知机制。原始O并不等于结构化Task State，O的分组效应另保存在server_revisit_effects.csv。

## 身份因素专属的排名事件

| router | representation | subgroup | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bge | R1 | switch | identity_inertia_event | 16.6605 | 15.1753 | 18.1885 | 1355 | 411 |
| bge | R1 | switch | identity_inertia_exit@5 | 3.1919 | 2.5168 | 3.9240 | 1355 | 411 |
| bm25 | R1 | switch | identity_inertia_event | 27.1771 | 25.6070 | 28.7346 | 1355 | 411 |
| bm25 | R1 | switch | identity_inertia_exit@5 | 4.7048 | 3.9575 | 5.5183 | 1355 | 411 |
| hybrid | R1 | switch | identity_inertia_event | 23.9299 | 22.3901 | 25.4257 | 1355 | 411 |
| hybrid | R1 | switch | identity_inertia_exit@5 | 4.1513 | 3.3778 | 4.9667 | 1355 | 411 |

这些事件分别比较F100−F000、F110−F010、F101−F001、F111−F011，严格保持同一A/O；先在每步四种AO背景中平均，再task bootstrap。因此是对四种诊断背景均匀平均的事件率，不是独立样本翻四倍，也不是自然执行中独特失败步骤的比例。LLM版本在formal_v1/identity_specific_censored_bootstrap.csv，只能观察Top5下界；不得与完整排序率直接等同。
