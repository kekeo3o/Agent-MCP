# Phase II 输入复核

{
  "tasks": 411,
  "noninitial_samples": 1616,
  "groups": {
    "switch": 1355,
    "repeat": 261
  },
  "max_input_tokens": 425,
  "source_inventory_files": 681,
  "budget_validation": "passed",
  "benchmark_role": "internal mechanism exploration, not independent confirmation"
}

旧统计从原始ranking重新计算，见phase1_recomputed_statistics.csv；旧文件完整读取/哈希与AST清单保存在data/metadata/phase2。R1为固定字段配额，R2为逐轮RRF，R3是确定性结构表示，均不借用被删字段预算。BGE512 token，旧BM25也被迫使用同一截断文本；H3/H5/H6共享末尾返回导致大量相同输入；旧no_names删除字段后会改变可用后缀。I字段不等于全部身份线索，参数/返回自然名称残留另表统计。用户请求本次全部保留；旧工具文档仍可能超过512，复用已有document_token_audit，LLM菜单另独立确定预算。全部同源数据均标内部探索，不作独立确认。
