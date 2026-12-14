# 生成式 Router 实际验证

本轮是同一公开 Benchmark 上的内部机制探索。Phase I 结果已经用于提出假设；本轮不构成独立确认。下一步参考工具仅代表一条已知可行路径。本文的命中、损害、惯性均为 reference-tool matching / 排名诊断，不是绝对工具正确性、实际执行失败或安全越权。

置信区间采用 seed=0 的 2000 次 task-level paired bootstrap，同任务全部步骤作为一个重采样簇，估计量为步骤加权平均。菜单/ID随机种子先在步骤内求平均。p值为中心化簇bootstrap的近似零假设尾概率，不是精确置换检验。主要比较预先固定；全局主表将 BM25、BGE 与 Qwen 的七个端点合并为21项 Holm 家族，由前两者融合而来的 Hybrid 单列7项家族；Holm不要求跨方法统计独立，本轮也不将同源数据视为独立复现。大量其余比较均为探索性，不能从某一条未校正显著结果推出普遍规律。

仅运行Qwen/Qwen3-1.7B-GGUF官方Q8_0（1.7B），llama.cpp b6000 commit4762ad73，官方权重revision90862c4b9d2787eaed51d12237eafdfe7c5f6077，文件SHA256=061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a。RTX2060 6GB全GPU卸载；没有用embedding模型冒充生成模型，也不是作者训练的ACE-Router。

| status | mode | samples | tasks | attempts | valid_outputs | invalid_outputs | elapsed_seconds | ranking_scope | retry_policy | cache_hits |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| completed | formal | 300 | 300 | 4800 | 4518 | 282 | 5383.0525 | Top5 only; no fabricated full ranks; MRR@5 | none; first output retained | 0 |

资源采样：`{"peak_gpu_total_used_mib": 3379, "peak_server_working_set_bytes": 2462507008, "resource_note": "GPU total device memory sampled every5s, not exclusive per-process allocation; RAM from Windows process counters"}`。GPU为设备总使用量每5秒采样，包含并发BGE，不等于独占模型显存。Windows峰值working set是服务器进程值。

## 格式与开销

| condition | group | attempts | valid | latency_mean | prompt_mean | output_mean | invalid_rate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G0 | repeat | 200 | 187 | 1.0547 | 1131.6400 | 36.9900 | 0.0650 |
| G0 | switch | 400 | 375 | 0.9259 | 1111.5900 | 36.8425 | 0.0625 |
| G1 | repeat | 200 | 191 | 1.0662 | 1153.4700 | 37.0500 | 0.0450 |
| G1 | switch | 400 | 367 | 0.9381 | 1130.3000 | 36.9425 | 0.0825 |
| G101 | repeat | 200 | 193 | 1.3241 | 1623.8000 | 37.3400 | 0.0350 |
| G101 | switch | 400 | 380 | 1.1688 | 1614.5100 | 37.2575 | 0.0500 |
| G110 | repeat | 200 | 186 | 1.0902 | 1216.6500 | 37.2050 | 0.0700 |
| G110 | switch | 400 | 372 | 0.9648 | 1183.2950 | 37.3875 | 0.0700 |
| G2 | repeat | 200 | 190 | 1.0975 | 1193.8200 | 37.0450 | 0.0500 |
| G2 | switch | 400 | 373 | 0.9522 | 1163.5850 | 36.9275 | 0.0675 |
| G3 | repeat | 200 | 192 | 1.2890 | 1600.9700 | 37.0700 | 0.0400 |
| G3 | switch | 400 | 378 | 1.1584 | 1594.8000 | 37.2075 | 0.0550 |
| G4 | repeat | 200 | 189 | 1.3268 | 1665.1500 | 36.9700 | 0.0550 |
| G4 | switch | 400 | 379 | 1.1855 | 1648.7950 | 37.1850 | 0.0525 |
| G5 | repeat | 200 | 190 | 1.3285 | 1687.9800 | 37.1950 | 0.0500 |
| G5 | switch | 400 | 376 | 1.1945 | 1668.5050 | 37.2125 | 0.0600 |

所有attempt为主分析；valid-only是条件化描述，不能解释为无偏性能。无效输出和完成原因保留。T001等短ID仍随机映射，位置由独立seed控制；输出格式只去除一个完整Markdown代码块，不修正ID。预正式smoke_v1中文argv加载失败0生成；v2 40次中28有效；显式短ID新协议v3为37/40有效。各版本保留独立文件，不混入正式匹配统计。

## 全局校正后的效应

| router | representation | subgroup | factor | metric | effect | ci_low | ci_high | n | n_tasks | p_holm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| qwen3_1.7b_q8 | LLM_native | repeat | I | hit@1 | 3.2500 | -1.0000 | 7.7500 | 100 | 100 | 1.0000 |
| qwen3_1.7b_q8 | LLM_native | switch | I | hit@1 | -1.5625 | -3.6875 | 0.4391 | 200 | 200 | 1.0000 |
| qwen3_1.7b_q8 | LLM_native | switch | O | hit@1 | -1.0625 | -3.0625 | 0.8750 | 200 | 200 | 1.0000 |
| qwen3_1.7b_q8 | LLM_native | switch | IxO | hit@1 | 2.6250 | 0.0000 | 5.6250 | 200 | 200 | 0.9810 |
| qwen3_1.7b_q8 | LLM_native | switch | I | hit@5 | -0.6250 | -3.9375 | 2.5000 | 200 | 200 | 1.0000 |
| qwen3_1.7b_q8 | LLM_native | switch | O | hit@5 | -1.1250 | -4.1875 | 2.0000 | 200 | 200 | 1.0000 |
| qwen3_1.7b_q8 | LLM_native | switch | IxO | hit@5 | 0.5000 | -3.8750 | 4.6250 | 200 | 200 | 1.0000 |

## 截尾排名诊断

| condition | metric | valid_pairs | all_pairs | effect | ci_low | ci_high | p_value | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G0 | rank_inertia_observed_lower_bound | 375 | 400 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 200 | 200 |
| G0 | rank_inertia_unidentified | 375 | 400 | 0.2400 | 0.1925 | 0.2900 | 0.0005 | 200 | 200 |
| G0 | inertia_exit5_observed | 375 | 400 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 200 | 200 |
| G1 | rank_inertia_observed_lower_bound | 353 | 400 | 0.1000 | 0.0675 | 0.1375 | 0.0005 | 200 | 200 |
| G1 | rank_inertia_unidentified | 353 | 400 | 0.2725 | 0.2225 | 0.3225 | 0.0005 | 200 | 200 |
| G1 | inertia_exit5_observed | 353 | 400 | 0.0350 | 0.0200 | 0.0525 | 0.0005 | 200 | 200 |
| G101 | rank_inertia_observed_lower_bound | 364 | 400 | 0.0975 | 0.0675 | 0.1275 | 0.0005 | 200 | 200 |
| G101 | rank_inertia_unidentified | 364 | 400 | 0.2700 | 0.2225 | 0.3200 | 0.0005 | 200 | 200 |
| G101 | inertia_exit5_observed | 364 | 400 | 0.0525 | 0.0325 | 0.0750 | 0.0005 | 200 | 200 |
| G110 | rank_inertia_observed_lower_bound | 359 | 400 | 0.0975 | 0.0675 | 0.1300 | 0.0005 | 200 | 200 |
| G110 | rank_inertia_unidentified | 359 | 400 | 0.2625 | 0.2150 | 0.3125 | 0.0005 | 200 | 200 |
| G110 | inertia_exit5_observed | 359 | 400 | 0.0550 | 0.0325 | 0.0800 | 0.0005 | 200 | 200 |
| G2 | rank_inertia_observed_lower_bound | 362 | 400 | 0.0550 | 0.0300 | 0.0800 | 0.0005 | 200 | 200 |
| G2 | rank_inertia_unidentified | 362 | 400 | 0.2750 | 0.2275 | 0.3275 | 0.0005 | 200 | 200 |
| G2 | inertia_exit5_observed | 362 | 400 | 0.0225 | 0.0100 | 0.0375 | 0.0045 | 200 | 200 |
| G3 | rank_inertia_observed_lower_bound | 364 | 400 | 0.0875 | 0.0600 | 0.1175 | 0.0005 | 200 | 200 |
| G3 | rank_inertia_unidentified | 364 | 400 | 0.2875 | 0.2425 | 0.3375 | 0.0005 | 200 | 200 |
| G3 | inertia_exit5_observed | 364 | 400 | 0.0425 | 0.0250 | 0.0625 | 0.0005 | 200 | 200 |
| G4 | rank_inertia_observed_lower_bound | 361 | 400 | 0.0975 | 0.0650 | 0.1300 | 0.0005 | 200 | 200 |
| G4 | rank_inertia_unidentified | 361 | 400 | 0.2850 | 0.2375 | 0.3350 | 0.0005 | 200 | 200 |
| G4 | inertia_exit5_observed | 361 | 400 | 0.0525 | 0.0300 | 0.0775 | 0.0005 | 200 | 200 |
| G5 | rank_inertia_observed_lower_bound | 361 | 400 | 0.1150 | 0.0825 | 0.1476 | 0.0005 | 200 | 200 |
| G5 | rank_inertia_unidentified | 361 | 400 | 0.2500 | 0.2050 | 0.2975 | 0.0005 | 200 | 200 |
| G5 | inertia_exit5_observed | 361 | 400 | 0.0600 | 0.0375 | 0.0825 | 0.0005 | 200 | 200 |

下界分母是所有面板步骤/排列（无效输出也不能删去）；另有valid_pairs用于了解识别覆盖。双方都不在Top5时，无法判断完整排名是否上升或下降。与检索器的全排序事件率不能直接比较。完整History与No-history在部分样本可能产生相同输出，不表示输入相同或机制相同。

## 迁移和长度控制

| run | samples | attempts | valid_outputs | elapsed_seconds |
| --- | --- | --- | --- | --- |
| repetition_v2 | 8 | 128 | 125 | 17.6217 |
| identity_v1 | 6 | 108 | 101 | 125.4697 |
| budget_sensitivity_v1 | 20 | 320 | 285 | 269.4840 |

重复/匿名ID迁移使用固定hash小面板，另一个固定诊断提示协议；其绝对命中率不与正式提示直接混合。budget_sensitivity使用同一面板的原生字段、placeholder长度匹配和与BGE相同字段文本，避免仅凭不同tokenizer预算作跨模型判断。小样本区间宽，不作普遍性结论。候选原名在真实描述/A/O中残留的情况单列审计，匿名不等于无语义。

当前只覆盖单个小型非思考模型和一种量化。结果不足以推断大模型、思考模式或主流Agent的普遍机制；更强本地模型或独立Benchmark应作为后续验证，而非现在使用付费API补齐“正结果”。


## 实际吞吐与无效原因

{
  "fresh_requests": 4800,
  "cached_conditions": 0,
  "request_latency_median_seconds": 1.0651108499951074,
  "request_latency_p95_seconds": 1.5333490750032075,
  "output_tokens_per_request_mean": 37.11625,
  "output_tokens_per_second_request_median": 35.06025460146864,
  "definition": "Output tokens / full request latency, includes prompt prefill and HTTP overhead; not pure decoder TPS"
}

| condition | group | invalid_reasons | attempts_with_reason |
| --- | --- | --- | --- |
| G0 | repeat | nonexistent_ids | 10 |
| G0 | repeat | too_few | 3 |
| G0 | switch | nonexistent_ids | 20 |
| G0 | switch | too_few | 5 |
| G1 | repeat | nonexistent_ids | 9 |
| G1 | switch | nonexistent_ids | 27 |
| G1 | switch | too_few | 6 |
| G101 | repeat | nonexistent_ids | 5 |
| G101 | repeat | too_few | 2 |
| G101 | switch | nonexistent_ids | 19 |
| G101 | switch | too_few | 1 |
| G110 | repeat | nonexistent_ids | 13 |
| G110 | repeat | too_few | 1 |
| G110 | switch | nonexistent_ids | 25 |
| G110 | switch | too_few | 3 |
| G2 | repeat | nonexistent_ids | 9 |
| G2 | repeat | too_few | 1 |
| G2 | switch | duplicate_ids | 2 |
| G2 | switch | nonexistent_ids | 21 |
| G2 | switch | too_few | 6 |
| G3 | repeat | nonexistent_ids | 7 |
| G3 | repeat | too_few | 1 |
| G3 | switch | nonexistent_ids | 19 |
| G3 | switch | too_few | 3 |
| G4 | repeat | nonexistent_ids | 10 |
| G4 | repeat | too_few | 1 |
| G4 | switch | duplicate_ids | 4 |
| G4 | switch | nonexistent_ids | 18 |
| G4 | switch | too_few | 1 |
| G5 | repeat | nonexistent_ids | 9 |
| G5 | repeat | too_few | 1 |
| G5 | switch | duplicate_ids | 1 |
| G5 | switch | nonexistent_ids | 22 |
| G5 | switch | too_few | 1 |

同一attempt可有多个无效原因，原因计数不能直接相加为独立样本数。`inference_error`属于基础设施/上下文错误，应与模型格式能力分开。all-attempt主分数保留这些条件记录，不把它们解释为安全或已识别的偏好缺失。


## 保持A/O不变的身份专属排名事件

| subgroup | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- |
| switch | valid_pair | 90.2500 | 87.8125 | 92.6250 | 200 | 200 |
| switch | identity_inertia_observed_lower_bound | 6.9375 | 5.3109 | 8.7500 | 200 | 200 |
| switch | identity_inertia_unidentified | 23.8125 | 20.3125 | 27.6266 | 200 | 200 |
| switch | identity_inertia_exit5_observed | 3.3750 | 2.4375 | 4.5000 | 200 | 200 |

| subgroup | metric | pair | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| switch | identity_inertia_observed_lower_bound | F000->F100 | 10.0000 | 6.7500 | 13.7500 | 200 | 200 |
| switch | identity_inertia_exit5_observed | F000->F100 | 3.5000 | 2.0000 | 5.2500 | 200 | 200 |
| switch | identity_inertia_observed_lower_bound | F001->F101 | 7.0000 | 4.5000 | 9.7500 | 200 | 200 |
| switch | identity_inertia_exit5_observed | F001->F101 | 3.7500 | 2.0000 | 5.7500 | 200 | 200 |
| switch | identity_inertia_observed_lower_bound | F010->F110 | 6.2500 | 4.0000 | 8.7500 | 200 | 200 |
| switch | identity_inertia_exit5_observed | F010->F110 | 4.0000 | 2.2500 | 6.0000 | 200 | 200 |
| switch | identity_inertia_observed_lower_bound | F011->F111 | 4.5000 | 2.5000 | 6.7500 | 200 | 200 |
| switch | identity_inertia_exit5_observed | F011->F111 | 2.2500 | 0.7500 | 4.0000 | 200 | 200 |

四种AO背景及两个排列先在步骤内平均。全背景平均可观察身份惯性下界为6.94%，参考退出Top5下界为3.38%；23.81%仍受Top5截尾而无法判定，另有无效配对。局部可识别排名变化确实存在；它与总体Hit主端点未获明确净损害证据并不矛盾。不是自然执行错误率，也不证明历史特有认知机制，需结合重复任意候选的对照。比例表已乘100为百分比。
