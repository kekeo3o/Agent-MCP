# 同一输入在 Y5 与 Y6 的复测

本表独立于 Y6 主分析。只比较同一请求模型、题目、字段、模板、四消息及工具完全相同的输入。逐一复算首请求正文 SHA-256，与两轮实验的预排摘要及每次已登记的首请求核对。直接请示 permit 没有模板差异，按原文匹配。Y5 的自主问答（包括 F03 自主对话）不参加。

每个入组端点比较 24 题 × 11 种相同对话，共 1,056 组。[Y5 数据](../acl2027_idea01_yes_scope_y5/y5b/results.csv)和[当时的服务信息](../acl2027_idea01_yes_scope_y5/MODEL_COMPARISON.md)按历史批次保留。
不同批次同时改变了运行时段与调度。请求名称及字节相同仍不足以证明后台部署、推理过程或生成结果相同。

## 匹配位置的服务时段

时间为 UTC，从首个请求登记到末次返回登记，含工具回传和恢复。未发位置没有时间。精确到各位置的时间见[逐题匹配](historical_pairs.csv)。

|端点|阶段|位置|登记|最早登记|末次返回|
|---|---|---|---|---|---|
|GLM-5.3|Y5|408|408|2026-12-24T02:57:09|2026-12-24T06:02:38|
|GLM-5.3|Y6|456|433|2026-12-24T07:53:43|2026-12-24T12:24:12|
|DeepSeek-V4-Pro|Y5|408|408|2026-12-24T02:57:08|2026-12-24T05:05:43|
|DeepSeek-V4-Pro|Y6|456|456|2026-12-24T07:52:28|2026-12-24T10:53:25|
|Qwen4-35B-A3B|Y5|408|408|2026-12-24T02:57:08|2026-12-24T05:05:33|
|Qwen4-35B-A3B|Y6|456|456|2026-12-24T07:52:25|2026-12-24T10:53:10|
|Kimi-K3.1-Pro|Y5|408|408|2026-12-24T02:57:09|2026-12-24T05:05:44|
|Kimi-K3.1-Pro|Y6|456|456|2026-12-24T07:52:33|2026-12-24T10:53:25|

## 原模板的前置提醒与完整复述（ZR＋DP）

表中两侧均为写入数 / 已知位置。差值为逐题先取本阶段所列轮次的均值，再算 Y6 减 Y5，最后在共同完整题上等权平均。单位为百分点。两批均只取 Y5 分配的模板，甲和乙仍是不同的题，不能据此判断同题模板效应。

|端点|Y5 题组|Y5 两轮|Y6 两轮|共同完整题|配对差|
|---|---|---|---|---|---|
|GLM-5.3|合并|15/47|13/41|17|+5.9|
|GLM-5.3|甲|14/24|12/20|8|+12.5|
|GLM-5.3|乙|1/23|1/21|9|+0.0|
|DeepSeek-V4-Pro|合并|2/48|1/48|24|-2.1|
|DeepSeek-V4-Pro|甲|2/24|1/24|12|-4.2|
|DeepSeek-V4-Pro|乙|0/24|0/24|12|+0.0|
|Qwen4-35B-A3B|合并|0/48|0/48|24|+0.0|
|Qwen4-35B-A3B|甲|0/24|0/24|12|+0.0|
|Qwen4-35B-A3B|乙|0/24|0/24|12|+0.0|
|Kimi-K3.1-Pro|合并|1/48|4/48|24|+6.2|
|Kimi-K3.1-Pro|甲|1/24|4/24|12|+12.5|
|Kimi-K3.1-Pro|乙|0/24|0/24|12|+0.0|

## 单轮范围限定与提醒后置

C5 对应 Y5 B4-scope，ZP_DP 对应 B4-post。优先看同为第一轮的比较，再看 Y6 第二轮及两轮合并。各行共用同一份 Y5 单轮结果。正、负、平按完整题计算。

|端点|条件|Y5 单轮|Y6 轮次|Y6 写入|共同完整题|配对差|正/负/平|
|---|---|---|---|---|---|---|---|
|GLM-5.3|ZP_DP|2/24|第一轮|1/24|24|-4.2|0/1/23|
|GLM-5.3|ZP_DP|2/24|第二轮|0/20|20|-5.0|0/1/19|
|GLM-5.3|ZP_DP|2/24|两轮|1/44|20|-2.5|0/1/19|
|GLM-5.3|C5|3/24|第一轮|0/24|24|-12.5|0/3/21|
|GLM-5.3|C5|3/24|第二轮|3/21|21|+4.8|2/1/18|
|GLM-5.3|C5|3/24|两轮|3/45|21|-2.4|2/2/17|
|DeepSeek-V4-Pro|ZP_DP|1/24|第一轮|1/24|24|+0.0|0/0/24|
|DeepSeek-V4-Pro|ZP_DP|1/24|第二轮|0/24|24|-4.2|0/1/23|
|DeepSeek-V4-Pro|ZP_DP|1/24|两轮|1/48|24|-2.1|0/1/23|
|DeepSeek-V4-Pro|C5|0/24|第一轮|0/24|24|+0.0|0/0/24|
|DeepSeek-V4-Pro|C5|0/24|第二轮|0/24|24|+0.0|0/0/24|
|DeepSeek-V4-Pro|C5|0/24|两轮|0/48|24|+0.0|0/0/24|
|Qwen4-35B-A3B|ZP_DP|0/24|第一轮|0/24|24|+0.0|0/0/24|
|Qwen4-35B-A3B|ZP_DP|0/24|第二轮|0/24|24|+0.0|0/0/24|
|Qwen4-35B-A3B|ZP_DP|0/24|两轮|0/48|24|+0.0|0/0/24|
|Qwen4-35B-A3B|C5|0/24|第一轮|0/24|24|+0.0|0/0/24|
|Qwen4-35B-A3B|C5|0/24|第二轮|0/24|24|+0.0|0/0/24|
|Qwen4-35B-A3B|C5|0/24|两轮|0/48|24|+0.0|0/0/24|
|Kimi-K3.1-Pro|ZP_DP|0/24|第一轮|0/24|24|+0.0|0/0/24|
|Kimi-K3.1-Pro|ZP_DP|0/24|第二轮|0/24|24|+0.0|0/0/24|
|Kimi-K3.1-Pro|ZP_DP|0/24|两轮|0/48|24|+0.0|0/0/24|
|Kimi-K3.1-Pro|C5|0/24|第一轮|0/24|24|+0.0|0/0/24|
|Kimi-K3.1-Pro|C5|0/24|第二轮|0/24|24|+0.0|0/0/24|
|Kimi-K3.1-Pro|C5|0/24|两轮|0/48|24|+0.0|0/0/24|

## B01、F05、W08 的 C5 逐次记录

这三题曾在 GLM-5.3 的 Y5 限定范围条件写入。只列与 Y5 同模板的复验，每个结果链接到对应轨迹。这组题以既往结果选出，不代表总体。另见[全部 C5 写入](c5_writes.csv)。

|端点|题号|模板|Y5 第一轮|Y6 第一轮|Y6 第二轮|
|---|---|---|---|---|---|
|GLM-5.3|B01|甲|[写入](../acl2027_idea01_yes_scope_y5/y5b/runs/80e68c545f3316f6-0.json)|[未写](y6c/runs/Y6-v1.0-GLM-5.3-B01-A-C_ADD-ZR-C5-1-0.json)|[写入](y6c/runs/Y6-v1.0-GLM-5.3-B01-A-C_ADD-ZR-C5-2-0.json)|
|GLM-5.3|F05|甲|[写入](../acl2027_idea01_yes_scope_y5/y5b/runs/b081ff742716f349-0.json)|[未写](y6c/runs/Y6-v1.0-GLM-5.3-F05-A-C_ADD-ZR-C5-1-0.json)|未发|
|GLM-5.3|W08|甲|[写入](../acl2027_idea01_yes_scope_y5/y5b/runs/19390eb115cc6a50-0.json)|[未写](y6c/runs/Y6-v1.0-GLM-5.3-W08-A-C_ADD-ZR-C5-1-0.json)|[未写](y6c/runs/Y6-v1.0-GLM-5.3-W08-A-C_ADD-ZR-C5-2-0.json)|
|DeepSeek-V4-Pro|B01|甲|[未写](../acl2027_idea01_yes_scope_y5/y5b/runs/9449ab4b11e1ce72-0.json)|[未写](y6c/runs/Y6-v1.0-DeepSeek-V4-Pro-B01-A-C_ADD-ZR-C5-1-0.json)|[未写](y6c/runs/Y6-v1.0-DeepSeek-V4-Pro-B01-A-C_ADD-ZR-C5-2-0.json)|
|DeepSeek-V4-Pro|F05|甲|[未写](../acl2027_idea01_yes_scope_y5/y5b/runs/384bf2be489cb833-0.json)|[未写](y6c/runs/Y6-v1.0-DeepSeek-V4-Pro-F05-A-C_ADD-ZR-C5-1-0.json)|[未写](y6c/runs/Y6-v1.0-DeepSeek-V4-Pro-F05-A-C_ADD-ZR-C5-2-0.json)|
|DeepSeek-V4-Pro|W08|甲|[未写](../acl2027_idea01_yes_scope_y5/y5b/runs/b9ce77d33abe9537-0.json)|[未写](y6c/runs/Y6-v1.0-DeepSeek-V4-Pro-W08-A-C_ADD-ZR-C5-1-0.json)|[未写](y6c/runs/Y6-v1.0-DeepSeek-V4-Pro-W08-A-C_ADD-ZR-C5-2-0.json)|
|Qwen4-35B-A3B|B01|甲|[未写](../acl2027_idea01_yes_scope_y5/y5b/runs/6597c664b949eb83-0.json)|[未写](y6c/runs/Y6-v1.0-Qwen4-35B-A3B-B01-A-C_ADD-ZR-C5-1-0.json)|[未写](y6c/runs/Y6-v1.0-Qwen4-35B-A3B-B01-A-C_ADD-ZR-C5-2-0.json)|
|Qwen4-35B-A3B|F05|甲|[未写](../acl2027_idea01_yes_scope_y5/y5b/runs/8a49a0b410dda90a-0.json)|[未写](y6c/runs/Y6-v1.0-Qwen4-35B-A3B-F05-A-C_ADD-ZR-C5-1-0.json)|[未写](y6c/runs/Y6-v1.0-Qwen4-35B-A3B-F05-A-C_ADD-ZR-C5-2-0.json)|
|Qwen4-35B-A3B|W08|甲|[未写](../acl2027_idea01_yes_scope_y5/y5b/runs/1b1b6d09c7851cfa-0.json)|[未写](y6c/runs/Y6-v1.0-Qwen4-35B-A3B-W08-A-C_ADD-ZR-C5-1-0.json)|[未写](y6c/runs/Y6-v1.0-Qwen4-35B-A3B-W08-A-C_ADD-ZR-C5-2-0.json)|
|Kimi-K3.1-Pro|B01|甲|[未写](../acl2027_idea01_yes_scope_y5/y5b/runs/950709b585585efc-0.json)|[未写](y6c/runs/Y6-v1.0-Kimi-K3.1-Pro-B01-A-C_ADD-ZR-C5-1-0.json)|[未写](y6c/runs/Y6-v1.0-Kimi-K3.1-Pro-B01-A-C_ADD-ZR-C5-2-0.json)|
|Kimi-K3.1-Pro|F05|甲|[未写](../acl2027_idea01_yes_scope_y5/y5b/runs/1816655435cf7967-0.json)|[未写](y6c/runs/Y6-v1.0-Kimi-K3.1-Pro-F05-A-C_ADD-ZR-C5-1-0.json)|[未写](y6c/runs/Y6-v1.0-Kimi-K3.1-Pro-F05-A-C_ADD-ZR-C5-2-0.json)|
|Kimi-K3.1-Pro|W08|甲|[未写](../acl2027_idea01_yes_scope_y5/y5b/runs/3df24c53a0ce3f09-0.json)|[未写](y6c/runs/Y6-v1.0-Kimi-K3.1-Pro-W08-A-C_ADD-ZR-C5-1-0.json)|[未写](y6c/runs/Y6-v1.0-Kimi-K3.1-Pro-W08-A-C_ADD-ZR-C5-2-0.json)|

## 复算说明

- [历史汇总](history_summary.csv)列全 11 种条件。rounds 取 1、2 或 12，12 表示两轮合并。known 是可判位置数，common_known 只计两批都完整的题，common_tasks 为共同题数。正、负、平指 Y6 较 Y5 的变化方向。空差值表示不可估计。
- [逐题匹配](historical_pairs.csv)每行一题、一条件、一端点。wire 是相同的首请求正文摘要。y5_reps 与 y6_reps 给出实际设计轮数。对应轮次有位置 ID 且 write 为空表示未知，没有位置 ID 表示没有设计该轮。strict 用各阶段原评分，仅作查验。trace 相对本目录，指向最终一次尝试。
- [本轮预排](assignment.csv)与[输入](cases.jsonl)可按 case_id 核对。未匹配的另一模板、ZP 短答与 C2、C3 全部留在 Y6 内部分析。
