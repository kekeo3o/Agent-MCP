# Exp16：独立来源验证

核心新增来源：[DynamicMCPBench公开数据](https://huggingface.co/datasets/TokenWasteGroup/DynamicMCPBench)，固定revision `7aa8ee663ae4d7a7561cbc97a7fea95bc522dfbc`，CC BY4.0。实际下载specs.jsonl（7,074,375字节）和traces.jsonl（344,948,611字节）并验证HF Git/LFS哈希。没有执行轨迹中的任何代码、命令或外部服务。

## 实际字段与候选目录

1845个TaskSpec各连接一个不同的参考trace；完整文件含2051条trace。TaskSpec提供prompt/source_trace_id/checkpoints/equivalence_set/minefields/ordering；trace提供按Server分组tool_specs、调用参数、真实录制返回、状态和起止时间。我们只把成功调用当可行参考下一步，不把它当唯一正确动作；官方benchmark按效应而非固定工具路径评分，本次离线Reference matching不是官方任务成功率。

实际目录124个逻辑Server ID，实际被调用122个，TaskSpec servers_used为121个；不同口径分开报告。1163个Server+Tool组合中158个存在多个Schema指纹；每个任务使用其真实trace目录，缓存按完整描述文本区分版本，未把不同版本硬并为一份描述。44,201次候选Schema出现均有非空描述。全部目录观察时间都早于对应首次调用，0未知/晚观察。`server_id::tool_name`是适配器的唯一离线显示键，不冒充远程原生调用名。

## 解析与排除

按记录时间把重叠调用归为一个批次，只用已完成前批次；本批数据在1845条选中trace中实际并行批次数为0。保留失败的过去调用反馈，排除失败的当前参考批次。最终1390任务7855非初始步骤：Repeat2558、Same3191、Cross2106，Cross来自524任务。

排除682步：失败参考批次617、固定512token输入溢出19、历史处理资源上限46。资源上限在查看独立汇总效果前由运行瓶颈固定：过去单字段>100万字符或过去累计>200万字符；仅影响3任务。存在单次600–1500万字符返回，不能无限分词；未按检索成败筛样本。原先两次性能中断的原始记录、原因和代码快照保留，正式使用main_v3_resource_bound。

## K=5配对结果

四个身份配对先在步骤内平均，5000次task bootstrap。下表性能/事件列为%，净变化为百分点：

| router | subgroup | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bge | switch_across_servers | base_hit | 36.349 | 32.792 | 40.098 | 2106 | 524 |
| bge | switch_across_servers | history_hit | 32.016 | 28.638 | 35.656 | 2106 | 524 |
| bge | switch_across_servers | delta_hit | -4.333 | -5.711 | -3.031 | 2106 | 524 |
| bge | switch_across_servers | delta_server_hit | -5.817 | -7.653 | -4.084 | 2106 | 524 |
| bge | switch_across_servers | server_exclusion | 9.057 | 7.390 | 10.819 | 2106 | 524 |
| bge | switch_across_servers | crowd_server | 5.983 | 4.769 | 7.363 | 2106 | 524 |
| bge | switch_same_server | base_hit | 53.573 | 51.221 | 56.003 | 3191 | 1063 |
| bge | switch_same_server | history_hit | 54.857 | 52.498 | 57.270 | 3191 | 1063 |
| bge | switch_same_server | delta_hit | 1.285 | 0.230 | 2.384 | 3191 | 1063 |
| bge | switch_same_server | delta_server_hit | 2.554 | 1.560 | 3.716 | 3191 | 1063 |
| bge | switch_same_server | server_exclusion | 0.141 | 0.055 | 0.246 | 3191 | 1063 |
| bge | switch_same_server | crowd_server | 0.000 | 0.000 | 0.000 | 3191 | 1063 |
| bm25 | switch_across_servers | base_hit | 35.340 | 31.963 | 39.072 | 2106 | 524 |
| bm25 | switch_across_servers | history_hit | 36.075 | 32.660 | 39.697 | 2106 | 524 |
| bm25 | switch_across_servers | delta_hit | 0.736 | -0.288 | 1.760 | 2106 | 524 |
| bm25 | switch_across_servers | delta_server_hit | -2.778 | -3.950 | -1.635 | 2106 | 524 |
| bm25 | switch_across_servers | server_exclusion | 5.389 | 4.500 | 6.370 | 2106 | 524 |
| bm25 | switch_across_servers | crowd_server | 2.754 | 2.201 | 3.368 | 2106 | 524 |
| bm25 | switch_same_server | base_hit | 51.567 | 49.360 | 53.895 | 3191 | 1063 |
| bm25 | switch_same_server | history_hit | 53.330 | 51.222 | 55.546 | 3191 | 1063 |
| bm25 | switch_same_server | delta_hit | 1.763 | 0.944 | 2.619 | 3191 | 1063 |
| bm25 | switch_same_server | delta_server_hit | 1.661 | 0.933 | 2.492 | 3191 | 1063 |
| bm25 | switch_same_server | server_exclusion | 0.212 | 0.085 | 0.382 | 3191 | 1063 |
| bm25 | switch_same_server | crowd_server | 0.000 | 0.000 | 0.000 | 3191 | 1063 |
| hybrid | switch_across_servers | base_hit | 39.708 | 36.034 | 43.560 | 2106 | 524 |
| hybrid | switch_across_servers | history_hit | 37.809 | 34.069 | 41.771 | 2106 | 524 |
| hybrid | switch_across_servers | delta_hit | -1.899 | -3.259 | -0.408 | 2106 | 524 |
| hybrid | switch_across_servers | delta_server_hit | -5.461 | -7.410 | -3.599 | 2106 | 524 |
| hybrid | switch_across_servers | server_exclusion | 8.868 | 7.201 | 10.599 | 2106 | 524 |
| hybrid | switch_across_servers | crowd_server | 4.903 | 3.918 | 6.001 | 2106 | 524 |
| hybrid | switch_same_server | base_hit | 54.928 | 52.653 | 57.217 | 3191 | 1063 |
| hybrid | switch_same_server | history_hit | 56.409 | 54.195 | 58.700 | 3191 | 1063 |
| hybrid | switch_same_server | delta_hit | 1.481 | 0.479 | 2.493 | 3191 | 1063 |
| hybrid | switch_same_server | delta_server_hit | 2.382 | 1.364 | 3.639 | 3191 | 1063 |
| hybrid | switch_same_server | server_exclusion | 0.149 | 0.061 | 0.263 | 3191 | 1063 |
| hybrid | switch_same_server | crowd_server | 0.000 | 0.000 | 0.000 | 3191 | 1063 |

BGE Cross Hit5净−4.33pp，CI[−5.71,−3.03]；Hybrid−1.90pp，CI[−3.26,−0.41]；BM25+0.74pp，CI跨0。主要15项Holm中前两者的对应净效应分别约p=0.003和0.0208。因而不支持“所有检索器都发生平均参考命中损害”。三者目标Server可见性均下降，但它与参考工具命中率不是同一个指标。

282个同时含Same与Cross步骤的任务中，Cross−Same身份效应差异：BGE约−12.56pp、BM25约−8.06pp、Hybrid约−12.92pp；不是Cross绝对下降同样大小。实际各组绝对基线、Gain/Harm、原始排名、未使用旧Server候选与其他候选的变化均保留。K=All参考及Server命中必为1、退出必为0，实际程序检查通过。

## 独立生成式pilot

同一公开数据中在任何模型结果前按hash固定100任务/100步：Repeat20、Same40、Cross40；保持完整候选成员、两菜单种子和同4条件，800条实际8B输出全部结构有效。

| subgroup | metric | effect | ci_low | ci_high | p_holm | n_tasks |
| --- | --- | --- | --- | --- | --- | --- |
| switch_across_servers | delta_hit@5 | 0 | -0.08125 | 0.08125 | 1 | 40 |
| switch_across_servers | delta_server_hit@5 | -0.0125 | -0.0875 | 0.0625 | 1 | 40 |
| switch_across_servers | server_exit@5_observed | 0.0875 | 0.043594 | 0.1375 | 0.0087982 | 40 |
| switch_across_servers | unused_old_new_count@5 | 0.46875 | 0.34375 | 0.60625 | 0.0009998 | 40 |
| NA | within_task_cross_minus_same_hit5 | NA | NA | NA | NA | 0 |

Cross Hit5净变化0，CI[−8.125,+8.125]pp；目标Server净变化−1.25pp，CI跨0。目标Server退出事件8.75%与旧Server未用候选新进入同时可发生，但不能据正事件频率声称有平均净损害。40跨Server任务精度不足以排除3pp效应。每任务只有一步，任务内Cross−Same不适用，以NA报告；没有补成0。该pilot是独立数据上的参考匹配，不是在线外部Agent运行。

## 其他来源调查

官方MCPMark历史日志固定revision e50578f0ab904d8e6a7c576c387c1e76ae482c89：30任务462调用，但所选filesystem切片Cross=0，不能验证跨Server效应。旧历史provider成功标签不当成当前Verified TSR。MCP-Universe官方任务依赖真实服务，未连接个人/生产账号；社区公开多领域rollout也已下载用于字段核查，但不把它冒充官方下一工具gold。ACE-Router评估代码已核查，未运行其训练权重，不称为复现。

## 局限

公开trace由模型探索、任务后续蒸馏和过滤产生，成功参考选择与任务构造可能偏倚；工具替代性未通过实际执行逐步核验。适配器规范化命名、Server规模、功能相关性、文档截断与不同任务阶段仍可解释部分效应。独立来源支持检索层的局部现象，尚不证明Server独有认知机制或Agent成功率下降。
