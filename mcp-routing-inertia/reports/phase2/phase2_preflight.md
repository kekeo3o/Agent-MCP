# Phase II 最终实际输入审计

{
  "actual_input_records": 110987,
  "all_original_queries_preserved": true,
  "max_retrieval_input_tokens": 411,
  "R2_field_invariance_violations": 0,
  "R2_round_field_groups": 13737,
  "initial_versions_preserved": "reports\\phase2\\preflight_initial",
  "identity_scope": "I is explicit field only; residual identities in A/O/descriptions remain"
}

本文件来自实际main_v1及atomic_identity_v1输入；初始preflight原版移存preflight_initial，未删除。源轨迹只使用batches[:step_id]；严格LLM前缀及菜单验证另见VALIDATION。history_input_audit包含实际输入/模型特征hash、字符与token、候选版本信息、原查询保留标记，完整输入见各run/input_audit.jsonl。任意两条可按相同任务步骤和模型特征hash直接比较，不同hash不保证不同的语义表征。R3身份片段缺陷及完整名称补充条件见REPRESENTATION_AUDIT_AMENDMENT。R2逐轮单独预算，总计算量不同，不是纯长度实验。
