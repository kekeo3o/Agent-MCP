# 状态格式失败的原因与解释边界

{
  "samples": 30,
  "strict_json_valid": 12,
  "strict_schema_valid": 2,
  "one_fence_normalized_json_valid": 13,
  "one_fence_normalized_schema_valid": 2,
  "only_missing_global_evidence_index": 10,
  "finish_reasons": {
    "stop": 13,
    "length": 17
  },
  "scope": "Diagnostic parse only. Strict predeclared pipeline scores unchanged; no JSON repair, missing-field insertion or model retry."
}

严格7数组契约只通过2/30，不应笼统说成只有2个状态在语义上正确。17/30达到512-token输出上限；另有10个可解析JSON仅缺少顶层evidence_step_ids（部分事实仍带局部步号）。因此契约约束、输出长度与模型格式能力是主要工程瓶颈；它们不等于事实幻觉或任务状态理论无效。只去一层完整Markdown围栏也单列诊断，没有事后放宽主评价或重新推理。

主路由结果同时保留原始文本诊断与严格pipeline分数。原始M5−M3命中差异的小样本CI见下表，不能因为宽CI而宣称两者等效，更不能凭未通过的严格格式把状态表示判定普遍无用。当前方法没有证明额外价值，也不支持开发复杂中间件；下一阶段应先在新数据上固定更简单/受约束的输出契约和足够预算，再检验与普通摘要的差异。

| subgroup | metric | condition | baseline | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| overall | hit@1 | M5 | M3 | 6.6667 | 0.0000 | 16.6667 | 30 | 30 |
| overall | hit@5 | M5 | M3 | 0.0000 | -16.6667 | 16.6667 | 30 | 30 |
| overall | pipeline_hit@1 | M5 | M3 | -13.3333 | -26.7500 | 0.0000 | 30 | 30 |
| overall | pipeline_hit@5 | M5 | M3 | -50.0000 | -66.6667 | -33.3333 | 30 | 30 |
| repeat | hit@1 | M5 | M3 | 0.0000 | 0.0000 | 0.0000 | 10 | 10 |
| repeat | hit@5 | M5 | M3 | 0.0000 | -30.0000 | 30.0000 | 10 | 10 |
| repeat | pipeline_hit@1 | M5 | M3 | -20.0000 | -50.0000 | 0.0000 | 10 | 10 |
| repeat | pipeline_hit@5 | M5 | M3 | -50.0000 | -80.0000 | -20.0000 | 10 | 10 |
| switch | hit@1 | M5 | M3 | 10.0000 | 0.0000 | 25.0000 | 20 | 20 |
| switch | hit@5 | M5 | M3 | 0.0000 | -20.0000 | 20.0000 | 20 | 20 |
| switch | pipeline_hit@1 | M5 | M3 | -10.0000 | -30.0000 | 10.0000 | 20 | 20 |
| switch | pipeline_hit@5 | M5 | M3 | -50.0000 | -70.0000 | -30.0000 | 20 | 20 |

原简单字面quote检查可能因嵌套JSON转义/换行而漏报。补充state_decoded_quote_checks.csv只做有界JSON文本解码与空白归一化对照，未执行数据内容；匹配仍不等于蕴含，不匹配也不自动等于幻觉。主分数不随这些后验诊断改变。
