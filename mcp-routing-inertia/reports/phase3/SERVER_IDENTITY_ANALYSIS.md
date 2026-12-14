# Exp14：名称、功能、分组与任务阶段

本轮 MCP-Atlas 结果是已探索数据上的内部机制研究。参考工具仅是一条已知可行路径；参考命中、候选可见性、真实执行成功和安全事件不得混称。逻辑目录 Server 分组不等于提供者或运行实例。置信区间为 task-level paired bootstrap，5000次、seed314159；四种背景/ID种子在步骤内先平均。大量机制比较属于探索性，不构成独立复现。

固定hash面板64任务245步骤，其中Cross105步。N0原名、N1功能名、N2匿名Server+功能、N3原Server+匿名Tool、N4匿名Tool+真实功能描述、N5匿名双ID、N6身份字段分开。3个映射种子先平均，真实参考标签和候选成员不变；可见身份记录集合在七视图之间固定。

## 显式身份字段版本

下表delta_hit/delta_server_hit为原始比例，spillover_difference为名次，不能直接把各列当百分比。

| router | representation | n | n_tasks | delta_hit | delta_server_hit | spillover_difference |
| --- | --- | --- | --- | --- | --- | --- |
| bge | N0 | 105 | 64 | -0.0190 | -0.0476 | 1.7663 |
| bge | N1 | 105 | 64 | -0.0190 | -0.0190 | 1.1647 |
| bge | N2 | 105 | 64 | -0.0254 | -0.0476 | 1.1510 |
| bge | N3 | 105 | 64 | -0.0032 | -0.0190 | 1.5156 |
| bge | N4 | 105 | 64 | -0.0032 | 0.0127 | 0.1574 |
| bge | N5 | 105 | 64 | 0.0127 | 0.0127 | 0.1019 |
| bge | N6 | 105 | 64 | 0.0127 | 0.0095 | 0.2371 |
| bm25 | N0 | 105 | 64 | -0.0381 | -0.0857 | 1.7955 |
| bm25 | N1 | 105 | 64 | -0.0286 | -0.0190 | 0.7392 |
| bm25 | N2 | 105 | 64 | -0.0381 | -0.0571 | 1.4985 |
| bm25 | N3 | 105 | 64 | -0.0190 | -0.0667 | 1.2103 |
| bm25 | N4 | 105 | 64 | 0.0000 | 0.0000 | -0.2524 |
| bm25 | N5 | 105 | 64 | 0.0000 | -0.0190 | 0.9113 |
| bm25 | N6 | 105 | 64 | 0.0095 | 0.0000 | 0.9633 |
| hybrid | N0 | 105 | 64 | -0.0381 | -0.0857 | 1.7240 |
| hybrid | N1 | 105 | 64 | -0.0286 | -0.0190 | 0.9029 |
| hybrid | N2 | 105 | 64 | -0.0317 | -0.0413 | 1.2842 |
| hybrid | N3 | 105 | 64 | -0.0159 | -0.0381 | 1.3625 |
| hybrid | N4 | 105 | 64 | -0.0508 | -0.0508 | -0.0364 |
| hybrid | N5 | 105 | 64 | -0.0254 | -0.0381 | 0.5863 |
| hybrid | N6 | 105 | 64 | -0.0159 | -0.0063 | 0.7491 |

## 移除Server前缀的配对差异

| router | subgroup | contrast | metric | effect | ci_low | ci_high | p_value | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bge | switch_across_servers | N1 minus N0 identity effect | delta_hit | 0.0000 | -0.0612 | 0.0571 | 1.0000 | 105 | 64 |
| bge | switch_across_servers | N1 minus N0 identity effect | delta_server_hit | 0.0286 | -0.0094 | 0.0734 | 0.2182 | 105 | 64 |
| bge | switch_across_servers | N1 minus N0 identity effect | spillover_difference | -0.6016 | -1.0078 | -0.2081 | 0.0038 | 58 | 47 |

BGE名次扩散差异减小0.60名，名义CI排除0；Cross Hit5净效应变化0pp，CI较宽。因此不能宣称前缀归一化已解决候选损害，或估计了一个稳定“解释百分比”。N4/N5等同时删去了功能名称的语义，属于信息视角干预，不是等语义格式变化。

## 真实/随机显示分组

| router | subgroup | contrast | effect | ci_low | ci_high | p_value | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bge | switch_across_servers | split_true server-only minus placeholder | -0.0159 | -0.2559 | 0.2081 | 0.8936 | 58 | 47 |
| bge | switch_across_servers | split_random server-only minus placeholder | 0.1063 | -0.0369 | 0.2870 | 0.1912 | 102 | 64 |
| bge | switch_across_servers | true minus random server-only, common eligible steps | 0.2172 | -0.2521 | 0.7162 | 0.3797 | 57 | 47 |
| bm25 | switch_across_servers | split_true server-only minus placeholder | 0.6299 | 0.3444 | 0.9631 | 0.0006 | 58 | 47 |
| bm25 | switch_across_servers | split_random server-only minus placeholder | 0.8302 | 0.6910 | 0.9814 | 0.0002 | 102 | 64 |
| bm25 | switch_across_servers | true minus random server-only, common eligible steps | -0.1965 | -0.4885 | 0.1135 | 0.2118 | 57 | 47 |
| hybrid | switch_across_servers | split_true server-only minus placeholder | 0.3969 | 0.1195 | 0.6814 | 0.0050 | 58 | 47 |
| hybrid | switch_across_servers | split_random server-only minus placeholder | 0.5517 | 0.4018 | 0.7076 | 0.0002 | 102 | 64 |
| hybrid | switch_across_servers | true minus random server-only, common eligible steps | 0.1289 | -0.2704 | 0.5240 | 0.5053 | 57 | 47 |

随机组只保持菜单内组大小，不代表工具重新部署。BM25可随随机标签提升同显示组工具，符合普通字符串重合；BGE对应效应较弱，不能把匿名ID结果当深层认知偏差。真实/随机组原始可用样本数不同，true-minus-random使用共同可用步骤，不拿105与58步直接作因果比较。

## 匿名化与截断审计

{
  "tasks_with_all_seven_name_views_no_document_truncation": 29,
  "total_panel_tasks": 64,
  "matched_identity_record_and_AO_violations": [],
  "document_rows": 40782,
  "truncated_fraction": 0.07660242263743809,
  "original_query_preserved": "explicit_fields yes; audited_reference_replacement changes literal qualified-name references only",
  "residual_server_measure": "literal substring count, ambiguous generic/brand words may remain; not proof of complete anonymity",
  "no_truncation_sensitivity": "availability-based exploratory subgroup, not outcome-selected or a replacement primary cohort"
}

旧consistent_replacement曾替换普通词内子串/参数名，可能改变实际功能文字，已排除机制结论，完整结果仍保留。audited_names_v2只替换有边界的完整工具身份引用；品牌、通用词和隐含功能语义仍可能泄露来源，绝不称彻底匿名。原始描述/参数定义保留，但BGE工具向量512token截断可随名称视图变化；无文档截断子集单列，只是可用性敏感性，不替换主面板。

## 当前阶段表示

30任务继承面板、Cross仅10步，使用先前candidate-blind真实前缀提取的状态与摘要。格式/语义错误保留，不以它们冒充人工当前子任务真值；P4没有独立盲审者，未执行。

| condition | identity | n | base_hit | history_hit | delta_hit | spillover_difference |
| --- | --- | --- | --- | --- | --- | --- |
| P0 | False | 10 | 0.6000 | 0.6000 | 0.0000 | 0.0000 |
| P0 | True | 10 | 0.6000 | 0.7000 | 0.1000 | 1.3897 |
| P1 | False | 10 | 0.6000 | 0.6000 | 0.0000 | 0.0000 |
| P1 | True | 10 | 0.6000 | 0.6000 | 0.0000 | 1.2323 |
| P2 | False | 10 | 0.6000 | 0.6000 | 0.0000 | 0.0000 |
| P2 | True | 10 | 0.6000 | 0.6000 | 0.0000 | 1.0612 |
| P3_state | False | 10 | 0.6000 | 0.6000 | 0.0000 | 0.0000 |
| P3_state | True | 10 | 0.6000 | 0.6000 | 0.0000 | 0.8145 |
| P3_summary | False | 10 | 0.5000 | 0.5000 | 0.0000 | 0.0000 |
| P3_summary | True | 10 | 0.5000 | 0.6000 | 0.1000 | 1.2879 |

本小面板不足以判定“阶段识别是否解释大部分效应”，尤其原始状态不可靠；不支持据此声称独立Server机制已经确立。

<!-- phase3-live-addendum -->

## 新增8B与阶段诊断

纠正后的group_controls_v2保持true/random条件相同ID字面集合和组大小，改变分配而非换一套数字。新8B20任务显式Server/Tool消融Cross12步，完整表在exp15_mechanism；全名/匿名条件不等信息，品牌残留未消除。

30任务候选盲8B进度摘要，Cross10步的生成式对照：

| metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- |
| p0_base_hit@5 | 70.000 | 45.000 | 95.000 | 10 | 10 |
| p0_identity_effect@5 | 0.000 | 0.000 | 0.000 | 10 | 10 |
| p3_base_hit@5 | 65.000 | 35.000 | 90.000 | 10 | 10 |
| p3_identity_effect@5 | 0.000 | 0.000 | 0.000 | 10 | 10 |
| identity_effect_difference_after_progress@5 | 0.000 | 0.000 | 0.000 | 10 | 10 |

小样本中零变化导致退化经验bootstrap，不是一般零概率。摘要未经人工事实/阶段审核；不能据此证明阶段解释成立或不存在。P4未执行。
