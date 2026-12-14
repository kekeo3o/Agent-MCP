# 结构化身份预算审计与显式补充条件

原R3的JSON行均可解析，但1205/1616步骤含被截短的身份值；格式有效不代表身份完整。所有原结果保留，不能单靠原R3效应减弱证明结构化方法有效。

补充条件R3_atomic仅以原子方式保留完整名称，预算I48/A64/O160不变，所有1616步的A/O hash与原R3逐一一致；不按结果筛选样本。保存于exp7/atomic_identity_v1，属于发现输入问题之后的探索性补充，不替换预设主结果。

| samples | complete_identity_records | incomplete_identity_records | identical_A_O_pairs | scope |
| --- | --- | --- | --- | --- |
| 1616 | 1617 | 0 | 1616 | Exploratory post-audit condition; original R3 results retained, not silently repaired |

| router | representation | subgroup | factor | metric | contrast | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bge | R3_atomic | repeat | I | hit@1 | effect | 15.0383 | 8.3625 | 23.9218 | 261 | 174 |
| bge | R3_atomic | switch | I | hit@1 | effect | 1.1255 | -0.1518 | 2.3613 | 1355 | 411 |
| bm25 | R3_atomic | repeat | I | hit@1 | effect | 29.6935 | 22.9247 | 36.9529 | 261 | 174 |
| bm25 | R3_atomic | switch | I | hit@1 | effect | -0.5904 | -1.4074 | 0.1812 | 1355 | 411 |
| hybrid | R3_atomic | repeat | I | hit@1 | effect | 25.2874 | 19.9604 | 31.1777 | 261 | 174 |
| hybrid | R3_atomic | switch | I | hit@1 | effect | -0.9410 | -2.2051 | 0.2759 | 1355 | 411 |

该预算基本只容纳最近一个完整名称（1617记录/1616步骤），所以相对R1同时改变可见身份数量/新近性，不能称纯JSON格式效应。Switch CI跨零，不能将其宣称为普遍有效缓解；Repeat仍有收益。主R1 Identity工具名称始终按完整原子保留，正式LLM同样采用原子名称规则，因此原R3片段问题没有污染主结果。
