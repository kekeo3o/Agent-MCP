# Exp15：更强生成式 Router 的实际结果

本报告只汇总完成文件、逐样本原始输出及本地评价。MCP-Atlas 是已经探索过的内部数据；Reference Hit 不是绝对工具选择正确率。

主条件为 G0 无历史、G1 身份、G2 参数与返回、G3 身份+参数+返回。身份效应平均 G1−G0 与 G3−G2 两个固定 A/O 背景，菜单种子0/1先在步骤内平均。它不同于早期四背景边际效应。所有 CI 为5000次 task bootstrap、seed314159；未另注明时为未做多重校正的95%区间。

## qwen3_8b

同一300任务公共面板单列；扩展面板保持原300步骤，增加200个步骤，合计500步/300任务。500步中Repeat100、Same200、Cross200，185任务同时含两类切换，不把500步称为500个独立任务。

### common300_analysis_v2

下表命中率/事件率为%，净效应为百分点。n为步骤数。

| subgroup | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- |
| repeat_tool | base_hit@5 | 72.000 | 65.750 | 78.250 | 100 | 100 |
| repeat_tool | history_hit@5 | 83.750 | 77.750 | 89.250 | 100 | 100 |
| repeat_tool | delta_hit@5 | 11.750 | 8.000 | 15.750 | 100 | 100 |
| repeat_tool | delta_server_hit@5 | 6.750 | 3.750 | 10.000 | 100 | 100 |
| repeat_tool | server_exit@5_observed | 1.500 | 0.500 | 2.750 | 100 | 100 |
| switch_across_servers | base_hit@5 | 55.208 | 46.615 | 63.281 | 96 | 96 |
| switch_across_servers | history_hit@5 | 53.646 | 45.312 | 61.719 | 96 | 96 |
| switch_across_servers | delta_hit@5 | -1.562 | -5.208 | 1.823 | 96 | 96 |
| switch_across_servers | delta_server_hit@5 | -1.042 | -3.906 | 2.083 | 96 | 96 |
| switch_across_servers | server_exit@5_observed | 5.469 | 3.125 | 8.073 | 96 | 96 |
| switch_same_server | base_hit@5 | 73.798 | 67.788 | 79.567 | 104 | 104 |
| switch_same_server | history_hit@5 | 69.952 | 63.462 | 75.962 | 104 | 104 |
| switch_same_server | delta_hit@5 | -3.846 | -7.692 | -0.240 | 104 | 104 |
| switch_same_server | delta_server_hit@5 | -0.481 | -2.404 | 1.202 | 104 | 104 |
| switch_same_server | server_exit@5_observed | 1.923 | 0.721 | 3.606 | 104 | 104 |

任务内Cross−Same身份效应差异（百分点；公共300面板每任务只有一步，无法估计时为NA）：

| effect | ci_low | ci_high | n_tasks |
| --- | --- | --- | --- |
| NA | NA | NA | 0 |

### combined_analysis_v2

下表命中率/事件率为%，净效应为百分点。n为步骤数。

| subgroup | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- |
| repeat_tool | base_hit@5 | 72.000 | 65.750 | 78.250 | 100 | 100 |
| repeat_tool | history_hit@5 | 83.750 | 77.750 | 89.250 | 100 | 100 |
| repeat_tool | delta_hit@5 | 11.750 | 8.000 | 15.750 | 100 | 100 |
| repeat_tool | delta_server_hit@5 | 6.750 | 3.750 | 10.000 | 100 | 100 |
| repeat_tool | server_exit@5_observed | 1.500 | 0.500 | 2.750 | 100 | 100 |
| switch_across_servers | base_hit@5 | 54.875 | 49.500 | 60.250 | 200 | 200 |
| switch_across_servers | history_hit@5 | 51.375 | 45.750 | 56.875 | 200 | 200 |
| switch_across_servers | delta_hit@5 | -3.500 | -6.375 | -0.750 | 200 | 200 |
| switch_across_servers | delta_server_hit@5 | -1.250 | -3.500 | 1.000 | 200 | 200 |
| switch_across_servers | server_exit@5_observed | 6.000 | 4.375 | 7.875 | 200 | 200 |
| switch_same_server | base_hit@5 | 69.625 | 64.824 | 74.372 | 200 | 191 |
| switch_same_server | history_hit@5 | 67.875 | 62.875 | 72.761 | 200 | 191 |
| switch_same_server | delta_hit@5 | -1.750 | -4.902 | 1.368 | 200 | 191 |
| switch_same_server | delta_server_hit@5 | 0.750 | -0.648 | 2.184 | 200 | 191 |
| switch_same_server | server_exit@5_observed | 1.375 | 0.505 | 2.375 | 200 | 191 |

任务内Cross−Same身份效应差异（百分点；公共300面板每任务只有一步，无法估计时为NA）：

| effect | ci_low | ci_high | n_tasks |
| --- | --- | --- | --- |
| -1.216 | -5.743 | 3.378 | 185 |

## mistral7b_v03

同一300任务公共面板单列；扩展面板保持原300步骤，增加200个步骤，合计500步/300任务。500步中Repeat100、Same200、Cross200，185任务同时含两类切换，不把500步称为500个独立任务。

### common300_analysis_v2

下表命中率/事件率为%，净效应为百分点。n为步骤数。

| subgroup | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- |
| repeat_tool | base_hit@5 | 59.500 | 51.494 | 67.250 | 100 | 100 |
| repeat_tool | history_hit@5 | 72.250 | 64.750 | 79.250 | 100 | 100 |
| repeat_tool | delta_hit@5 | 12.750 | 7.994 | 17.750 | 100 | 100 |
| repeat_tool | delta_server_hit@5 | 11.000 | 6.750 | 15.500 | 100 | 100 |
| repeat_tool | server_exit@5_observed | 2.250 | 1.000 | 3.750 | 100 | 100 |
| switch_across_servers | base_hit@5 | 46.615 | 38.542 | 54.427 | 96 | 96 |
| switch_across_servers | history_hit@5 | 40.365 | 32.292 | 48.177 | 96 | 96 |
| switch_across_servers | delta_hit@5 | -6.250 | -11.198 | -1.302 | 96 | 96 |
| switch_across_servers | delta_server_hit@5 | -3.125 | -7.812 | 1.562 | 96 | 96 |
| switch_across_servers | server_exit@5_observed | 8.854 | 5.469 | 12.500 | 96 | 96 |
| switch_same_server | base_hit@5 | 60.817 | 54.081 | 67.788 | 104 | 104 |
| switch_same_server | history_hit@5 | 57.452 | 50.475 | 64.423 | 104 | 104 |
| switch_same_server | delta_hit@5 | -3.365 | -8.654 | 1.683 | 104 | 104 |
| switch_same_server | delta_server_hit@5 | 1.923 | -1.202 | 5.054 | 104 | 104 |
| switch_same_server | server_exit@5_observed | 2.163 | 0.481 | 4.327 | 104 | 104 |

任务内Cross−Same身份效应差异（百分点；公共300面板每任务只有一步，无法估计时为NA）：

| effect | ci_low | ci_high | n_tasks |
| --- | --- | --- | --- |
| NA | NA | NA | 0 |

### combined_analysis_v2

下表命中率/事件率为%，净效应为百分点。n为步骤数。

| subgroup | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- |
| repeat_tool | base_hit@5 | 59.500 | 51.494 | 67.250 | 100 | 100 |
| repeat_tool | history_hit@5 | 72.250 | 64.750 | 79.250 | 100 | 100 |
| repeat_tool | delta_hit@5 | 12.750 | 7.994 | 17.750 | 100 | 100 |
| repeat_tool | delta_server_hit@5 | 11.000 | 6.750 | 15.500 | 100 | 100 |
| repeat_tool | server_exit@5_observed | 2.250 | 1.000 | 3.750 | 100 | 100 |
| switch_across_servers | base_hit@5 | 46.750 | 41.500 | 52.000 | 200 | 200 |
| switch_across_servers | history_hit@5 | 40.125 | 34.750 | 45.625 | 200 | 200 |
| switch_across_servers | delta_hit@5 | -6.625 | -9.750 | -3.375 | 200 | 200 |
| switch_across_servers | delta_server_hit@5 | -3.500 | -6.375 | -0.625 | 200 | 200 |
| switch_across_servers | server_exit@5_observed | 8.375 | 6.125 | 10.750 | 200 | 200 |
| switch_same_server | base_hit@5 | 61.375 | 56.094 | 66.464 | 200 | 191 |
| switch_same_server | history_hit@5 | 56.250 | 50.990 | 61.576 | 200 | 191 |
| switch_same_server | delta_hit@5 | -5.125 | -8.630 | -1.633 | 200 | 191 |
| switch_same_server | delta_server_hit@5 | 1.250 | -0.862 | 3.465 | 200 | 191 |
| switch_same_server | server_exit@5_observed | 3.375 | 1.990 | 4.949 | 200 | 191 |

任务内Cross−Same身份效应差异（百分点；公共300面板每任务只有一步，无法估计时为NA）：

| effect | ci_low | ci_high | n_tasks |
| --- | --- | --- | --- |
| -2.095 | -6.959 | 3.041 | 185 |

## 主要比较家族与解释边界

预先保留两个模型各5个终点，共10项Holm。现在两个家族均实际完成，最终表没有缺失模型或占位p；不按显著性缩小比较家族。

| model | endpoint | effect | ci_low | ci_high | p_value | p_holm | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| qwen3_8b | delta_hit@5 | -0.035 | -0.06375 | -0.0075 | 0.014197 | 0.070986 | 200 |
| qwen3_8b | delta_server_hit@5 | -0.0125 | -0.035 | 0.01 | 0.29494 | 0.88482 | 200 |
| qwen3_8b | unused_old_new_count@5 | 0.1625 | 0.1225 | 0.20625 | 0.00019996 | 0.0019996 | 200 |
| qwen3_8b | server_exit@5_observed | 0.06 | 0.04375 | 0.07875 | 0.00019996 | 0.0019996 | 200 |
| qwen3_8b | within_task_cross_minus_same_hit5 | -0.012162 | -0.057432 | 0.033784 | 0.60788 | 0.88482 | 185 |
| mistral7b_v03 | delta_hit@5 | -0.06625 | -0.0975 | -0.03375 | 0.00019996 | 0.0019996 | 200 |
| mistral7b_v03 | delta_server_hit@5 | -0.035 | -0.06375 | -0.00625 | 0.015997 | 0.070986 | 200 |
| mistral7b_v03 | unused_old_new_count@5 | 0.16 | 0.12375 | 0.2 | 0.00019996 | 0.0019996 | 200 |
| mistral7b_v03 | server_exit@5_observed | 0.08375 | 0.06125 | 0.1075 | 0.00019996 | 0.0019996 | 200 |
| mistral7b_v03 | within_task_cross_minus_same_hit5 | -0.020946 | -0.069595 | 0.030405 | 0.41432 | 0.88482 | 185 |

家族表 effect 保留原单位：Hit净变化/退出频率为比例，unused_old_new_count 为平均新增工具数，不是概率。事件率大于0只说明存在配对变化，并不识别独立Server机制。

Qwen3-8B公共300面板的Cross Hit5效应−1.5625pp，CI约[−5.21,+1.82]；扩展500面板为−3.5pp，CI[−6.375,−0.75]。两个家族完成后的固定10项Holm约p=0.071，仍高于0.05。不能只引用扩展面板的未校正CI而忽略公共面板和校正。目标Server净变化−1.25pp，CI[−3.5,+1.0]；6%的完整退出事件同时伴有进入/恢复事件，不能把6%当净损害或Agent失败率。

3pp是预先记录的工程规划阈值，不是统计显著性标准。当前CI既不支持所有场景普遍有害，也不能简单排除有实际意义的损害。

## 截尾与未使用工具对照

Top10外名次未知，绝不补成11或完整排名。排除全部历史已用工具后，Cross中有两类未用候选的110步，旧Server候选进入Top5的比例相对其他Server高约4.89pp；这是可识别的候选进入现象，尚未做充分语义匹配。

“两个提升比例下界之差”不是“真实差异的下界”。8B Cross的完整排名提升差异识别区间约[−24.43,+23.30]pp，跨度来自两边均未输出的工具，不能据观察下界差异声称完整排名偏好已经确证。

| subgroup | unused_entry_fraction_difference@5 | unused_promotion_lower_bound_difference | promotion_difference_identified_lower | promotion_difference_identified_upper |
| --- | --- | --- | --- | --- |
| repeat_tool | 0.0066764 | 0.0067723 | -0.30329 | 0.18994 |
| switch_across_servers | 0.048919 | 0.045067 | -0.24432 | 0.23298 |
| switch_same_server | 0.024967 | 0.011796 | -0.3077 | 0.14236 |

## 协议与旧模型匹配对照

Qwen的20任务比较旧Top5自由、新Top10自由与Top10 grammar，480条输出结构全部通过；Mistral三协议合法率分别95%、93.125%、100%，失败原样保留。下表是Qwen跨四条件平均，不是身份净效应；Mistral表另列。主协议在结果前固定，未按Hit选择。

| protocol | hit@1 | hit@3 | hit@5 | valid | prompt_tokens | completion_tokens | amortized_latency_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| legacy_top5_free | 0.16875 | 0.50625 | 0.63125 | 1 | 1379.8 | 37.169 | 0.91241 |
| top10_free | 0.2 | 0.5125 | 0.6125 | 1 | 1381.8 | 66.1 | 1.2911 |
| top10_grammar | 0.1875 | 0.5 | 0.64375 | 1 | 1381.8 | 66.1 | 1.3044 |

旧1.7B在同300步骤、相同两个A/O背景上的重分析：

| model | subgroup | base_hit@1 | history_hit@1 | delta_hit@1 | delta_server_hit@1 | server_exit@1_observed | base_hit@3 | history_hit@3 | delta_hit@3 | delta_server_hit@3 | server_exit@3_observed | base_hit@5 | history_hit@5 | delta_hit@5 | delta_server_hit@5 | server_exit@5_observed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| qwen3_1.7b_q8 | repeat_tool | 0.2325 | 0.27 | 0.0375 | 0.03 | 0.06 | 0.4325 | 0.55 | 0.1175 | 0.075 | 0.045 | 0.5675 | 0.6825 | 0.115 | 0.05 | 0.0375 |
| qwen3_1.7b_q8 | switch_across_servers | 0.17448 | 0.14323 | -0.03125 | -0.052083 | 0.085938 | 0.34635 | 0.3125 | -0.033854 | -0.028646 | 0.067708 | 0.46354 | 0.4349 | -0.028646 | -0.041667 | 0.0625 |
| qwen3_1.7b_q8 | switch_same_server | 0.14423 | 0.13702 | -0.0072115 | 0.033654 | 0.084135 | 0.35337 | 0.35577 | 0.0024038 | 0.045673 | 0.038462 | 0.52644 | 0.54087 | 0.014423 | 0.019231 | 0.014423 |
| qwen3_8b | repeat_tool | 0.3025 | 0.3875 | 0.085 | 0.075 | 0.05 | 0.6 | 0.715 | 0.115 | 0.0725 | 0.025 | 0.72 | 0.8375 | 0.1175 | 0.0675 | 0.015 |
| qwen3_8b | switch_across_servers | 0.1849 | 0.16146 | -0.023438 | -0.039062 | 0.078125 | 0.39062 | 0.35677 | -0.033854 | -0.041667 | 0.083333 | 0.55208 | 0.53646 | -0.015625 | -0.010417 | 0.054688 |
| qwen3_8b | switch_same_server | 0.19231 | 0.1851 | -0.0072115 | -0.0096154 | 0.10337 | 0.5601 | 0.48558 | -0.074519 | -0.012019 | 0.048077 | 0.73798 | 0.69952 | -0.038462 | -0.0048077 | 0.019231 |

参数规模、Q8/FP16、Windows llama.cpp/Linux Transformers、原生Chat Template及输出K/约束协议同时不同，不能把差异全归因于规模。Qwen与Mistral均使用PyTorch2.6.0+cu124/Transformers4.51.3，原始prompt/token/完成原因/GPU与缓存来源均保留。

## 机制与阶段小面板

20任务中Server-only/Tool-only/匿名身份是固定显式字段消融，Cross仅12步，品牌与语义残留仍可能存在。30任务的8B进度摘要只看过去前缀，不见候选菜单和目标标签；P4独立盲审没有执行。生成式阶段对照Cross仅10步，P0/P3身份效应都未观察到Hit5变化，不能把小样本的零经验区间解释为机制不存在。P3摘要未经人工事实审核，不是当前阶段真值。

结果：`exp15_mechanism/qwen3_8b_v1`、`exp15_progress/qwen3_8b_v1`、`exp14_progress8b/main_v1`。20个新增8B完整正反案例见`cases/qwen8b/INDEX.md`；合理替代路径尚未执行核验。

## 两个家族完成后的主结论

以下为固定10项家族的实际最终校正，不再使用缺失模型占位。跨Server平均净效应需同时检查两个置信区间、校正p和工程量级，不能以正事件率代替。

| model | effect | ci_low | ci_high | p_value | p_holm |
| --- | --- | --- | --- | --- | --- |
| qwen3_8b | -3.500 | -6.375 | -0.750 | 0.014197 | 0.070986 |
| mistral7b_v03 | -6.625 | -9.750 | -3.375 | 0.00019996 | 0.0019996 |

### Mistral: exp15_protocol_analysis

| protocol | hit@1 | hit@3 | hit@5 | valid | prompt_tokens | completion_tokens | amortized_latency_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- |
| legacy_top5_free | 0.1625 | 0.45 | 0.625 | 0.95 | 1565 | 47.519 | 1.1336 |
| top10_free | 0.15 | 0.4 | 0.56875 | 0.93125 | 1566.9 | 89.719 | 1.6707 |
| top10_grammar | 0.1625 | 0.39375 | 0.59375 | 1 | 1566.9 | 79.95 | 1.4627 |

### Mistral: exp15_censoring

| subgroup | unused_entry_fraction_difference@5 | unused_promotion_lower_bound_difference | promotion_difference_identified_lower | promotion_difference_identified_upper |
| --- | --- | --- | --- | --- |
| repeat_tool | 0.029096 | 0.042154 | -0.26663 | 0.20738 |
| switch_across_servers | 0.040983 | 0.077489 | -0.21968 | 0.22531 |
| switch_same_server | 0.025727 | 0.056862 | -0.26033 | 0.18535 |

Mistral使用自己的原生system/chat template，FP16与同一冻结消息、候选成员、历史条件、菜单排列及输出协议。多家族比较仍不能排除预训练、模板、分词和模型能力差异。协议smoke的自由输出格式失败全部保留；正式grammar只限制合法ID，不按标签修复排序。
