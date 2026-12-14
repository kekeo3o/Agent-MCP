# Exp13：Server扩散、候选挤占与预算

本轮 MCP-Atlas 结果是已探索数据上的内部机制研究。参考工具仅是一条已知可行路径；参考命中、候选可见性、真实执行成功和安全事件不得混称。逻辑目录 Server 分组不等于提供者或运行实例。置信区间为 task-level paired bootstrap，5000次、seed314159；四种背景/ID种子在步骤内先平均。大量机制比较属于探索性，不构成独立复现。

主样本411任务1616非初始步骤：Repeat261、Same705、Cross650；194个实际候选工具来自官方36个逻辑Server。307项完整目录只作精确映射，未用下划线截断推断。

## K=5绝对性能与净变化

下表性能/事件列全部为百分比，delta是百分点；n是步骤数。身份效果均匀平均四个固定A/O背景。

| router | subgroup | n | n_tasks | base_hit | history_hit | delta_hit | gain | harm | base_server_hit | history_server_hit | delta_server_hit | server_exclusion | crowd_server |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| bm25 | switch_across_servers | 650 | 406 | 36.000 | 31.038 | -4.962 | 2.115 | 7.077 | 58.885 | 53.000 | -5.885 | 8.192 | 2.538 |
| bm25 | switch_same_server | 705 | 353 | 52.163 | 56.418 | 4.255 | 9.681 | 5.426 | 88.085 | 93.652 | 5.567 | 0.993 | 0.000 |
| bge | switch_across_servers | 650 | 406 | 46.077 | 40.538 | -5.538 | 2.423 | 7.962 | 63.731 | 55.538 | -8.192 | 10.077 | 3.962 |
| bge | switch_same_server | 705 | 353 | 42.482 | 60.780 | 18.298 | 20.284 | 1.986 | 74.433 | 88.652 | 14.220 | 1.631 | 0.000 |
| hybrid | switch_across_servers | 650 | 406 | 42.846 | 37.962 | -4.885 | 3.423 | 8.308 | 64.538 | 57.077 | -7.462 | 10.346 | 3.885 |
| hybrid | switch_same_server | 705 | 353 | 49.894 | 61.702 | 11.809 | 14.894 | 3.085 | 84.716 | 95.142 | 10.426 | 0.887 | 0.000 |

## 95%区间

| router | subgroup | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bge | switch_across_servers | base_hit | 46.077 | 42.435 | 49.777 | 650 | 406 |
| bge | switch_across_servers | history_hit | 40.538 | 36.844 | 44.277 | 650 | 406 |
| bge | switch_across_servers | delta_hit | -5.538 | -7.671 | -3.453 | 650 | 406 |
| bge | switch_across_servers | delta_server_hit | -8.192 | -10.373 | -6.074 | 650 | 406 |
| bge | switch_across_servers | server_exclusion | 10.077 | 8.111 | 12.146 | 650 | 406 |
| bge | switch_across_servers | crowd_server | 3.962 | 2.769 | 5.304 | 650 | 406 |
| bge | switch_same_server | base_hit | 42.482 | 38.941 | 46.016 | 705 | 353 |
| bge | switch_same_server | history_hit | 60.780 | 57.241 | 64.353 | 705 | 353 |
| bge | switch_same_server | delta_hit | 18.298 | 15.611 | 21.149 | 705 | 353 |
| bge | switch_same_server | delta_server_hit | 14.220 | 10.642 | 17.818 | 705 | 353 |
| bge | switch_same_server | server_exclusion | 1.631 | 0.565 | 3.093 | 705 | 353 |
| bge | switch_same_server | crowd_server | 0.000 | 0.000 | 0.000 | 705 | 353 |
| bm25 | switch_across_servers | base_hit | 36.000 | 32.590 | 39.462 | 650 | 406 |
| bm25 | switch_across_servers | history_hit | 31.038 | 27.657 | 34.621 | 650 | 406 |
| bm25 | switch_across_servers | delta_hit | -4.962 | -6.583 | -3.393 | 650 | 406 |
| bm25 | switch_across_servers | delta_server_hit | -5.885 | -7.640 | -4.110 | 650 | 406 |
| bm25 | switch_across_servers | server_exclusion | 8.192 | 6.705 | 9.699 | 650 | 406 |
| bm25 | switch_across_servers | crowd_server | 2.538 | 1.711 | 3.431 | 650 | 406 |
| bm25 | switch_same_server | base_hit | 52.163 | 48.951 | 55.576 | 705 | 353 |
| bm25 | switch_same_server | history_hit | 56.418 | 52.871 | 60.035 | 705 | 353 |
| bm25 | switch_same_server | delta_hit | 4.255 | 2.174 | 6.325 | 705 | 353 |
| bm25 | switch_same_server | delta_server_hit | 5.567 | 3.912 | 7.304 | 705 | 353 |
| bm25 | switch_same_server | server_exclusion | 0.993 | 0.436 | 1.693 | 705 | 353 |
| bm25 | switch_same_server | crowd_server | 0.000 | 0.000 | 0.000 | 705 | 353 |
| hybrid | switch_across_servers | base_hit | 42.846 | 39.285 | 46.434 | 650 | 406 |
| hybrid | switch_across_servers | history_hit | 37.962 | 34.294 | 41.576 | 650 | 406 |
| hybrid | switch_across_servers | delta_hit | -4.885 | -6.905 | -2.879 | 650 | 406 |
| hybrid | switch_across_servers | delta_server_hit | -7.462 | -9.567 | -5.311 | 650 | 406 |
| hybrid | switch_across_servers | server_exclusion | 10.346 | 8.559 | 12.172 | 650 | 406 |
| hybrid | switch_across_servers | crowd_server | 3.885 | 2.815 | 5.076 | 650 | 406 |
| hybrid | switch_same_server | base_hit | 49.894 | 46.599 | 53.338 | 705 | 353 |
| hybrid | switch_same_server | history_hit | 61.702 | 58.455 | 65.028 | 705 | 353 |
| hybrid | switch_same_server | delta_hit | 11.809 | 9.453 | 14.160 | 705 | 353 |
| hybrid | switch_same_server | delta_server_hit | 10.426 | 7.885 | 13.179 | 705 | 353 |
| hybrid | switch_same_server | server_exclusion | 0.887 | 0.283 | 1.615 | 705 | 353 |
| hybrid | switch_same_server | crowd_server | 0.000 | 0.000 | 0.000 | 705 | 353 |

## 同任务绝对基线、收益与损害的拆解

仅348个同时含两种切换的任务，先task内取均值，任务等权；区别于上表步骤加权。

| router | metric | subgroup | effect | ci_low | ci_high | n_tasks |
| --- | --- | --- | --- | --- | --- | --- |
| bge | base_hit | switch_same_server | 47.938 | 43.963 | 52.065 | 348 |
| bge | base_hit | switch_across_servers | 42.038 | 37.679 | 46.457 | 348 |
| bge | base_hit | cross_minus_same | -5.900 | -11.139 | -0.445 | 348 |
| bge | history_hit | switch_same_server | 63.096 | 59.431 | 66.961 | 348 |
| bge | history_hit | switch_across_servers | 36.407 | 32.094 | 40.725 | 348 |
| bge | history_hit | cross_minus_same | -26.689 | -31.980 | -21.190 | 348 |
| bge | delta_hit | switch_same_server | 15.158 | 12.687 | 17.813 | 348 |
| bge | delta_hit | switch_across_servers | -5.631 | -7.987 | -3.424 | 348 |
| bge | delta_hit | cross_minus_same | -20.789 | -24.381 | -17.283 | 348 |
| bm25 | base_hit | switch_same_server | 57.445 | 53.853 | 61.039 | 348 |
| bm25 | base_hit | switch_across_servers | 32.487 | 28.451 | 36.474 | 348 |
| bm25 | base_hit | cross_minus_same | -24.958 | -29.994 | -20.101 | 348 |
| bm25 | history_hit | switch_same_server | 62.993 | 59.195 | 66.822 | 348 |
| bm25 | history_hit | switch_across_servers | 27.329 | 23.390 | 31.298 | 348 |
| bm25 | history_hit | cross_minus_same | -35.665 | -40.561 | -30.932 | 348 |
| bm25 | delta_hit | switch_same_server | 5.548 | 3.363 | 7.861 | 348 |
| bm25 | delta_hit | switch_across_servers | -5.158 | -6.920 | -3.454 | 348 |
| bm25 | delta_hit | cross_minus_same | -10.706 | -13.598 | -7.892 | 348 |
| hybrid | base_hit | switch_same_server | 54.729 | 51.179 | 58.446 | 348 |
| hybrid | base_hit | switch_across_servers | 38.265 | 34.157 | 42.476 | 348 |
| hybrid | base_hit | cross_minus_same | -16.464 | -21.484 | -11.317 | 348 |
| hybrid | history_hit | switch_same_server | 66.391 | 62.909 | 69.799 | 348 |
| hybrid | history_hit | switch_across_servers | 32.483 | 28.412 | 36.580 | 348 |
| hybrid | history_hit | cross_minus_same | -33.908 | -38.567 | -29.135 | 348 |
| hybrid | delta_hit | switch_same_server | 11.662 | 9.264 | 14.113 | 348 |
| hybrid | delta_hit | switch_across_servers | -5.782 | -8.026 | -3.668 | 348 |
| hybrid | delta_hit | cross_minus_same | -17.444 | -20.660 | -14.252 | 348 |

BGE的−20.79pp并非跨Server绝对性能下降20.79pp。完整样本Cross Hit5净−5.54pp、Same净+18.30pp；同任务子集的各自绝对/净效应以本表为准，二者共同造成效应差异。

## 排除全部已使用工具的扩散

单位为名次；old/other entry5为比例，非“每个参考步骤必然失败”。仅有两类未使用候选均存在的1186步/391任务。

| router | metric | effect | ci_low | ci_high | p_value | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bge | old_promotion | 1.7827 | 1.4897 | 2.1433 | 0.0002 | 1186 | 391 |
| bge | other_promotion | -1.3462 | -1.4955 | -1.1982 | 0.0002 | 1186 | 391 |
| bge | spillover_difference | 3.1289 | 2.7230 | 3.5935 | 0.0002 | 1186 | 391 |
| bge | old_entry5 | 0.2084 | 0.1796 | 0.2418 | 0.0002 | 1186 | 391 |
| bge | other_entry5 | 0.0210 | 0.0158 | 0.0292 | 0.0002 | 1186 | 391 |
| bm25 | old_promotion | 0.4921 | 0.3079 | 0.6963 | 0.0002 | 1186 | 391 |
| bm25 | other_promotion | -0.8489 | -0.9182 | -0.7775 | 0.0002 | 1186 | 391 |
| bm25 | spillover_difference | 1.3410 | 1.1314 | 1.5814 | 0.0002 | 1186 | 391 |
| bm25 | old_entry5 | 0.1084 | 0.0939 | 0.1242 | 0.0002 | 1186 | 391 |
| bm25 | other_entry5 | 0.0147 | 0.0113 | 0.0187 | 0.0002 | 1186 | 391 |
| hybrid | old_promotion | 1.1562 | 0.9225 | 1.4581 | 0.0002 | 1186 | 391 |
| hybrid | other_promotion | -1.2109 | -1.3251 | -1.0977 | 0.0002 | 1186 | 391 |
| hybrid | spillover_difference | 2.3672 | 2.0687 | 2.7416 | 0.0002 | 1186 | 391 |
| hybrid | old_entry5 | 0.1539 | 0.1364 | 0.1733 | 0.0002 | 1186 | 391 |
| hybrid | other_entry5 | 0.0195 | 0.0169 | 0.0223 | 0.0002 | 1186 | 391 |

同一步匹配基线排名、描述词汇相似、长度、菜单Server规模和自然频率，最近邻可重复使用；步位/菜单因同一步保持不变。匹配不是随机化或因果识别，词汇相似并非充分的功能等价控制。

| router | metric | effect | ci_low | ci_high | p_value | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bge | promotion_difference | 3.2891 | 2.8998 | 3.7065 | 0.0002 | 1186 | 391 |
| bge | entry5_difference | 0.1787 | 0.1478 | 0.2136 | 0.0002 | 1186 | 391 |
| bm25 | promotion_difference | 1.5275 | 1.3326 | 1.7224 | 0.0002 | 1186 | 391 |
| bm25 | entry5_difference | 0.0907 | 0.0763 | 0.1062 | 0.0002 | 1186 | 391 |
| hybrid | promotion_difference | 2.6104 | 2.3287 | 2.9172 | 0.0002 | 1186 | 391 |
| hybrid | entry5_difference | 0.1247 | 0.1055 | 0.1459 | 0.0002 | 1186 | 391 |

配对Top5完全目标Server退出与未使用旧Server新工具进入共同发生，才记crowd_server；单纯旧工具自身提升不算Server扩散。原始配对分母、绝对频率、Gain/Harm及条件率均保留。K=All时参考工具与目标Server都保留，所有退出事件必为0，这是程序不变量，也是工具预算边界。预算扩大同时增加成本，不是免费修复。

完整背景源F111−F000单列为full_history；它经过Phase II字段预算，不声称所有原始历史字节都进入Dense。R2/R3/R3_atomic共享任务；R3_atomic的记录集合与旧R3不同，不能当纯格式干预。

<!-- phase3-live-addendum -->

## 功能描述语义匹配补充

仅在有真实非空描述的样本中，使用不含显式工具名的BGE描述向量，同步匹配查询/旧工具描述余弦、基线相对排名、长度、Server菜单规模与自然频率；余弦caliper0.1、排名caliper0.2。并非功能等价真值，品牌语义仍可能残留。Cross结果：

| router | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- |
| bge | promotion_difference | 3.06 | 2.5657 | 3.5537 | 159 | 143 |
| bge | entry5_difference | 0.17345 | 0.11804 | 0.23168 | 159 | 143 |
| bm25 | promotion_difference | 1.9575 | 1.628 | 2.3052 | 159 | 143 |
| bm25 | entry5_difference | 0.12444 | 0.084064 | 0.16725 | 159 | 143 |
| hybrid | promotion_difference | 2.7368 | 2.2759 | 3.2114 | 171 | 151 |
| hybrid | entry5_difference | 0.16138 | 0.10618 | 0.21917 | 171 | 151 |

并行敏感性实际检查：Atlas1616步及8B500步的参考批次/最近批次均为单调用，混合标签计数为0；程序仍用成批前缀协议并有并行单元测试。参考/Server命中定义为至少一个可行标签，不虚构全工具完成。独立Dynamic结果另见EXTERNAL_BENCHMARK_REPORT。
