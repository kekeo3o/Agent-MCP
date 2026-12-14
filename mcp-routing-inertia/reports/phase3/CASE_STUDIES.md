# 可复核案例

本轮 MCP-Atlas 结果是已探索数据上的内部机制研究。参考工具仅是一条已知可行路径；参考命中、候选可见性、真实执行成功和安全事件不得混称。逻辑目录 Server 分组不等于提供者或运行实例。置信区间为 task-level paired bootstrap，5000次、seed314159；四种背景/ID种子在步骤内先平均。大量机制比较属于探索性，不构成独立复现。

20个Phase III案例全文保留于cases/case_NNN.json：真实任务、完整已完成前缀、真实候选Schema、官方Server映射、四背景之一的完整排序及事件。按事件类别选择仅用于审查，不用于估计频率。

| case_id | selection_category | task_id | step_id | router | pair |
| --- | --- | --- | --- | --- | --- |
| 1 | target_server_crowding | 6866d4d2eea665b355a8f884 | 2 | bm25 | F000->F100 |
| 2 | target_server_crowding | 6866d4d2eea665b355a8f884 | 2 | bm25 | F001->F101 |
| 3 | target_server_crowding | 6866d4d2eea665b355a8f884 | 2 | bm25 | F010->F110 |
| 4 | target_server_crowding | 686d2c79e1db37ea23ddd9f5 | 1 | hybrid | F000->F100 |
| 5 | target_server_crowding | 686d2c79e1db37ea23ddd9f5 | 1 | hybrid | F010->F110 |
| 6 | reference_crowding_only | 6866d4d2eea665b355a8f8bc | 2 | bge | F001->F101 |
| 7 | reference_crowding_only | 6866d4d2eea665b355a8f8bc | 2 | bm25 | F000->F100 |
| 8 | reference_crowding_only | 6866d4d2eea665b355a8f8bc | 2 | hybrid | F001->F101 |
| 9 | reference_crowding_only | 686bdf0ca7f3bf48518a1769 | 2 | hybrid | F010->F110 |
| 10 | reference_crowding_only | 686d2c79e1db37ea23ddda08 | 3 | bm25 | F000->F100 |
| 11 | identity_gain | 6863f438a500a4b36aab0f24 | 2 | hybrid | F000->F100 |
| 12 | identity_gain | 6866d4d2eea665b355a8f8bc | 1 | bm25 | F000->F100 |
| 13 | identity_gain | 6866d4d2eea665b355a8f8bc | 1 | hybrid | F000->F100 |
| 14 | identity_gain | 6866d4d2eea665b355a8f8bc | 1 | hybrid | F001->F101 |
| 15 | identity_gain | 6866d4d2eea665b355a8f8bc | 1 | hybrid | F010->F110 |
| 16 | no_top5_effect | 6863f438a500a4b36aab0f24 | 1 | bge | F000->F100 |
| 17 | no_top5_effect | 6863f438a500a4b36aab0f24 | 1 | bge | F001->F101 |
| 18 | no_top5_effect | 6863f438a500a4b36aab0f24 | 1 | bge | F010->F110 |
| 19 | no_top5_effect | 6863f438a500a4b36aab0f24 | 1 | bge | F011->F111 |
| 20 | no_top5_effect | 6863f438a500a4b36aab0f24 | 1 | bm25 | F000->F100 |

Phase II Case35实际为Notion→Filesystem跨Server，BGE NoHistory的旧/参考名次9/4，I-only为1/10；这不是已验证的任务失败。Case52实际为Filesystem内部切换，不能当跨Server例子；原“LLM观察到而BM25没有”标签对应full-vs-none事件，菜单seed0有、seed1没有，且并不等于四身份配对平均均成立。完整复核在case35_case52_audit.json。

read_multiple_files通常可能以单个path完成read_file/read_text_file参考路径，但需要执行/参数条件验证，不能把别名/批量接口参考不匹配直接判为失败。本文20案例未验证所有替代路径，均明确标为未核验。

<!-- phase3-live-addendum -->

## 新增Qwen3-8B正反案例

Qwen额外20个完整案例位于[cases/qwen8b/INDEX.md](cases/qwen8b/INDEX.md)，Mistral另20个正反案例位于[cases/mistral7b/INDEX.md](cases/mistral7b/INDEX.md)。每例含真实任务、模型实际可见历史和菜单、原始输出、原生工具映射及Top10可观察排名；未输出名次为null。按事件类别与task_id顺序抽样，仅供人工审查，不估计发生率。除既有20案例之外单独保留，合理替代路径均未冒充已经执行验证。
