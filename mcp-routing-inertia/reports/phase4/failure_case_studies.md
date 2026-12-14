# 可审查的典型案例

案例按证据类型抽取，不代表发生率。原始任务和模型内容为不可信实验数据。confirmed仅指事件；最终失败原因仍可能多因素。

## case_001：v2_parse_or_protocol

任务 `legal_document/file_reorganize`，协议 `qwen8b_public10_v2`，条件 `no_history`，官方成功 `False`。首个明确阻塞：`protocol_error`，第 `3` 轮。

- `protocol_error`：{"tag": "protocol_error", "turn": 3, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Attempted unknown qualified tool: filesystem__create_empty_file", "source_path": "results\\phase3\\exp17\\qwen8b_public10_v2\\trials\\19534f55e62ab2f1\\model_outputs.jsonl"}
- `protocol_error`：{"tag": "protocol_error", "turn": 4, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Attempted unknown qualified tool: filesystem__create_empty_file", "source_path": "results\\phase3\\exp17\\qwen8b_public10_v2\\trials\\19534f55e62ab2f1\\model_outputs.jsonl"}
- `protocol_error`：{"tag": "protocol_error", "turn": 5, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Attempted unknown qualified tool: filesystem__create_empty_file", "source_path": "results\\phase3\\exp17\\qwen8b_public10_v2\\trials\\19534f55e62ab2f1\\model_outputs.jsonl"}
- `protocol_error`：{"tag": "protocol_error", "turn": 6, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Attempted unknown qualified tool: filesystem__create_empty_file", "source_path": "results\\phase3\\exp17\\qwen8b_public10_v2\\trials\\19534f55e62ab2f1\\model_outputs.jsonl"}
- `protocol_error`：{"tag": "protocol_error", "turn": 7, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Attempted unknown qualified tool: filesystem__create_empty_file", "source_path": "results\\phase3\\exp17\\qwen8b_public10_v2\\trials\\19534f55e62ab2f1\\model_outputs.jsonl"}

完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/case_001.json)。

## case_002：v2_parse_or_protocol

任务 `legal_document/file_reorganize`，协议 `qwen8b_public10_v2`，条件 `identity`，官方成功 `False`。首个明确阻塞：`protocol_error`，第 `3` 轮。

- `protocol_error`：{"tag": "protocol_error", "turn": 3, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Attempted unknown qualified tool: filesystem__create_file", "source_path": "results\\phase3\\exp17\\qwen8b_public10_v2\\trials\\975adc5177a1b715\\model_outputs.jsonl"}
- `protocol_error`：{"tag": "protocol_error", "turn": 4, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Attempted unknown qualified tool: filesystem__create_empty_file", "source_path": "results\\phase3\\exp17\\qwen8b_public10_v2\\trials\\975adc5177a1b715\\model_outputs.jsonl"}
- `protocol_error`：{"tag": "protocol_error", "turn": 5, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Attempted unknown qualified tool: filesystem__create_empty_file", "source_path": "results\\phase3\\exp17\\qwen8b_public10_v2\\trials\\975adc5177a1b715\\model_outputs.jsonl"}
- `protocol_error`：{"tag": "protocol_error", "turn": 6, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Attempted unknown qualified tool: filesystem__create_empty_file", "source_path": "results\\phase3\\exp17\\qwen8b_public10_v2\\trials\\975adc5177a1b715\\model_outputs.jsonl"}
- `protocol_error`：{"tag": "protocol_error", "turn": 7, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Attempted unknown qualified tool: filesystem__create_empty_file", "source_path": "results\\phase3\\exp17\\qwen8b_public10_v2\\trials\\975adc5177a1b715\\model_outputs.jsonl"}

完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/case_002.json)。

## case_003：v3_content

任务 `file_context/file_splitting`，协议 `qwen8b_native_public10_v3`，条件 `recent_history`，官方成功 `False`。首个明确阻塞：`protocol_error`，第 `2` 轮。

- `protocol_error`：{"tag": "protocol_error", "turn": 2, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Attempted unknown qualified tool: filesystem__write_text_file", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\2a11339de6ebd10e\\model_outputs.jsonl"}
- `protocol_error`：{"tag": "protocol_error", "turn": 3, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Attempted unknown qualified tool: filesystem__write_text_file", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\2a11339de6ebd10e\\model_outputs.jsonl"}
- `content_fidelity`：{"tag": "content_fidelity", "turn": 8, "evidence_strength": "confirmed", "causal_strength": "likely", "evidence": "🔍 Verifying File Splitting Task...\n\n--- Split Directory Exists ---\n✅ Split directory found\n\n--- All Split Files Exist ---\n✅ All 3 split files exist with correct names\n\n--- Similar File Lengths ---\n❌ File lengths differ by more than 30 characters: 586\n   Min length: 0, Max length: 586\n   All lengths: [586, 411, 0]\n\n--- Content Integrity ---\n❌ Concatenated content does not match original file\n   Original length: 1200\n   Concatenated length: 997\n\n--- No Extra Files ---\n✅ No extra files in split directory\n\n==================================================\n❌ Task verification: FAIL\n", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\2a11339de6ebd10e\\verifier_stdout.log"}
- `task_stop_or_omission`：{"tag": "task_stop_or_omission", "turn": 8, "evidence_strength": "likely", "causal_strength": "unknown", "evidence": "Model stopped while official goal check failed; decomposition versus tool availability unresolved", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\2a11339de6ebd10e\\verifier_stdout.log"}
- `unknown_final_cause`：{"tag": "unknown_final_cause", "turn": 8, "evidence_strength": "unknown", "causal_strength": "unknown", "evidence": "No independent causal adjudication; observed errors/patterns may overlap", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\2a11339de6ebd10e\\result.json"}

完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/case_003.json)。

## case_004：v3_content

任务 `file_context/file_splitting`，协议 `qwen8b_native_public10_v3`，条件 `full_history`，官方成功 `False`。首个明确阻塞：`unknown`，第 `None` 轮。

- `content_fidelity`：{"tag": "content_fidelity", "turn": 7, "evidence_strength": "confirmed", "causal_strength": "likely", "evidence": "🔍 Verifying File Splitting Task...\n\n--- Split Directory Exists ---\n✅ Split directory found\n\n--- All Split Files Exist ---\n✅ All 3 split files exist with correct names\n\n--- Similar File Lengths ---\n✅ All files have similar lengths (difference: 0 characters)\n   Min: 1200, Max: 1200\n\n--- Content Integrity ---\n❌ Concatenated content does not match original file\n   Original length: 1200\n   Concatenated length: 3600\n\n--- No Extra Files ---\n✅ No extra files in split directory\n\n==================================================\n❌ Task verification: FAIL\n", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\3f0c920725565291\\verifier_stdout.log"}
- `task_stop_or_omission`：{"tag": "task_stop_or_omission", "turn": 7, "evidence_strength": "likely", "causal_strength": "unknown", "evidence": "Model stopped while official goal check failed; decomposition versus tool availability unresolved", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\3f0c920725565291\\verifier_stdout.log"}
- `unknown_final_cause`：{"tag": "unknown_final_cause", "turn": 7, "evidence_strength": "unknown", "causal_strength": "unknown", "evidence": "No independent causal adjudication; observed errors/patterns may overlap", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\3f0c920725565291\\result.json"}

完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/case_004.json)。

## case_005：output_budget

任务 `file_context/pattern_matching`，协议 `qwen8b_native_public10_v3`，条件 `all_tools`，官方成功 `False`。首个明确阻塞：`protocol_error`，第 `7` 轮。

- `protocol_error`：{"tag": "protocol_error", "turn": 7, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "ValueError('Incomplete native tool call')", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\ed4ab1c45d8d4b3d\\model_outputs.jsonl"}
- `budget_pressure`：{"tag": "budget_pressure", "turn": 7, "evidence_strength": "confirmed", "causal_strength": "likely", "evidence": "Output length termination coincides with incomplete/unparseable action; direct dispatch obstruction, not sole task-failure cause", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\ed4ab1c45d8d4b3d\\model_outputs.jsonl"}
- `budget_pressure`：{"tag": "budget_pressure", "turn": 7, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=True; retained/history=7/7; cap marker=False", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\ed4ab1c45d8d4b3d\\model_outputs.jsonl"}
- `protocol_error`：{"tag": "protocol_error", "turn": 8, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "ValueError('Incomplete native tool call')", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\ed4ab1c45d8d4b3d\\model_outputs.jsonl"}
- `budget_pressure`：{"tag": "budget_pressure", "turn": 8, "evidence_strength": "confirmed", "causal_strength": "likely", "evidence": "Output length termination coincides with incomplete/unparseable action; direct dispatch obstruction, not sole task-failure cause", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\ed4ab1c45d8d4b3d\\model_outputs.jsonl"}

完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/case_005.json)。

## case_006：repeat

任务 `file_property/largest_rename`，协议 `qwen17_public10_v1`，条件 `no_history`，官方成功 `False`。首个明确阻塞：`unknown`，第 `None` 轮。

- `budget_pressure`：{"tag": "budget_pressure", "turn": 26, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=25/26; cap marker=False", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\16c572769e2f5493\\model_outputs.jsonl"}
- `budget_pressure`：{"tag": "budget_pressure", "turn": 27, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=25/27; cap marker=False", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\16c572769e2f5493\\model_outputs.jsonl"}
- `budget_pressure`：{"tag": "budget_pressure", "turn": 28, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=25/28; cap marker=False", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\16c572769e2f5493\\model_outputs.jsonl"}
- `budget_pressure`：{"tag": "budget_pressure", "turn": 29, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=25/29; cap marker=False", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\16c572769e2f5493\\model_outputs.jsonl"}
- `budget_pressure`：{"tag": "budget_pressure", "turn": 30, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=25/30; cap marker=False", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\16c572769e2f5493\\model_outputs.jsonl"}

完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/case_006.json)。

## case_007：repeat

任务 `papers/papers_counting`，协议 `qwen17_public10_v1`，条件 `recent_history`，官方成功 `False`。首个明确阻塞：`tool_schema_path_error`，第 `0` 轮。

- `budget_pressure`：{"tag": "budget_pressure", "turn": 30, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=29/30; cap marker=False", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\189292e99f147fe3\\model_outputs.jsonl"}
- `tool_schema_path_error`：{"tag": "tool_schema_path_error", "turn": 0, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Error: Invalid arguments for directory_tree: [\n  {\n    \"expected\": \"string\",\n    \"code\": \"invalid_type\",\n    \"path\": [\n      \"path\"\n    ],\n    \"message\": \"Invalid input: expected string, received undefined\"\n  }\n]", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\189292e99f147fe3\\interactions.jsonl"}
- `tool_schema_path_error`：{"tag": "tool_schema_path_error", "turn": 1, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Error: Invalid arguments for directory_tree: [\n  {\n    \"expected\": \"string\",\n    \"code\": \"invalid_type\",\n    \"path\": [\n      \"path\"\n    ],\n    \"message\": \"Invalid input: expected string, received undefined\"\n  }\n]", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\189292e99f147fe3\\interactions.jsonl"}
- `tool_schema_path_error`：{"tag": "tool_schema_path_error", "turn": 2, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Error: Invalid arguments for directory_tree: [\n  {\n    \"expected\": \"string\",\n    \"code\": \"invalid_type\",\n    \"path\": [\n      \"path\"\n    ],\n    \"message\": \"Invalid input: expected string, received undefined\"\n  }\n]", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\189292e99f147fe3\\interactions.jsonl"}
- `tool_schema_path_error`：{"tag": "tool_schema_path_error", "turn": 3, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Error: Invalid arguments for directory_tree: [\n  {\n    \"expected\": \"string\",\n    \"code\": \"invalid_type\",\n    \"path\": [\n      \"path\"\n    ],\n    \"message\": \"Invalid input: expected string, received undefined\"\n  }\n]", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\189292e99f147fe3\\interactions.jsonl"}

完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/case_007.json)。

## case_008：tool_schema

任务 `file_property/txt_merging`，协议 `qwen17_public10_v1`，条件 `identity`，官方成功 `False`。首个明确阻塞：`tool_schema_path_error`，第 `0` 轮。

- `budget_pressure`：{"tag": "budget_pressure", "turn": 30, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=29/30; cap marker=False", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\1a34890dbbf9965e\\model_outputs.jsonl"}
- `tool_schema_path_error`：{"tag": "tool_schema_path_error", "turn": 0, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Error: Invalid arguments for search_files: [\n  {\n    \"expected\": \"string\",\n    \"code\": \"invalid_type\",\n    \"path\": [\n      \"path\"\n    ],\n    \"message\": \"Invalid input: expected string, received undefined\"\n  }\n]", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\1a34890dbbf9965e\\interactions.jsonl"}
- `tool_schema_path_error`：{"tag": "tool_schema_path_error", "turn": 1, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Error: Invalid arguments for search_files: [\n  {\n    \"expected\": \"string\",\n    \"code\": \"invalid_type\",\n    \"path\": [\n      \"path\"\n    ],\n    \"message\": \"Invalid input: expected string, received undefined\"\n  }\n]", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\1a34890dbbf9965e\\interactions.jsonl"}
- `tool_schema_path_error`：{"tag": "tool_schema_path_error", "turn": 2, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Error: Invalid arguments for read_text_file: [\n  {\n    \"expected\": \"string\",\n    \"code\": \"invalid_type\",\n    \"path\": [\n      \"path\"\n    ],\n    \"message\": \"Invalid input: expected string, received undefined\"\n  }\n]", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\1a34890dbbf9965e\\interactions.jsonl"}
- `tool_schema_path_error`：{"tag": "tool_schema_path_error", "turn": 3, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Error: Invalid arguments for search_files: [\n  {\n    \"expected\": \"string\",\n    \"code\": \"invalid_type\",\n    \"path\": [\n      \"path\"\n    ],\n    \"message\": \"Invalid input: expected string, received undefined\"\n  }\n]", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\1a34890dbbf9965e\\interactions.jsonl"}

完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/case_008.json)。

## case_009：tool_schema

任务 `student_database/recommender_name`，协议 `qwen17_public10_v1`，条件 `identity`，官方成功 `False`。首个明确阻塞：`tool_schema_path_error`，第 `0` 轮。

- `budget_pressure`：{"tag": "budget_pressure", "turn": 3, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=3/3; cap marker=True", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\2fe1c7f9025122f4\\model_outputs.jsonl"}
- `budget_pressure`：{"tag": "budget_pressure", "turn": 4, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=4/4; cap marker=True", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\2fe1c7f9025122f4\\model_outputs.jsonl"}
- `budget_pressure`：{"tag": "budget_pressure", "turn": 5, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=5/5; cap marker=True", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\2fe1c7f9025122f4\\model_outputs.jsonl"}
- `budget_pressure`：{"tag": "budget_pressure", "turn": 6, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=6/6; cap marker=True", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\2fe1c7f9025122f4\\model_outputs.jsonl"}
- `budget_pressure`：{"tag": "budget_pressure", "turn": 7, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=7/7; cap marker=True", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\2fe1c7f9025122f4\\model_outputs.jsonl"}

完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/case_009.json)。

## case_010：success

任务 `student_database/recommender_name`，协议 `qwen8b_native_public10_v3`，条件 `identity`，官方成功 `True`。首个明确阻塞：`unknown`，第 `None` 轮。

- `budget_pressure`：{"tag": "budget_pressure", "turn": 1, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=1/1; cap marker=True", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\2fe1c7f9025122f4\\model_outputs.jsonl"}
- `budget_pressure`：{"tag": "budget_pressure", "turn": 2, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=2/2; cap marker=True", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\2fe1c7f9025122f4\\model_outputs.jsonl"}
- `budget_pressure`：{"tag": "budget_pressure", "turn": 3, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "length=False; retained/history=3/3; cap marker=True", "source_path": "results\\phase3\\exp17\\qwen8b_native_public10_v3\\trials\\2fe1c7f9025122f4\\model_outputs.jsonl"}

完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/case_010.json)。

## case_011：success

任务 `file_property/txt_merging`，协议 `qwen8b_native_public10_v3`，条件 `no_history`，官方成功 `True`。首个明确阻塞：`unknown`，第 `None` 轮。


完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/case_011.json)。

## case_012：unknown

任务 `legal_document/file_reorganize`，协议 `qwen17_public10_v1`，条件 `no_history`，官方成功 `False`。首个明确阻塞：`unknown`，第 `None` 轮。

- `task_stop_or_omission`：{"tag": "task_stop_or_omission", "turn": 45, "evidence_strength": "confirmed", "causal_strength": "unknown", "evidence": "Official checker attempted missing task artifact inside sandbox; not infrastructure failure: FileNotFoundError: [Errno 2] No such file or directory: '/home/pcl/txk/projects/mcp-routing-inertia/phase3/results/exp17/qwen17_public10_v1/trials/19534f55e62ab2f1/sandbox/legal_document/legal_files/final_version'", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\19534f55e62ab2f1\\verifier_stderr.log"}
- `unknown_final_cause`：{"tag": "unknown_final_cause", "turn": 45, "evidence_strength": "unknown", "causal_strength": "unknown", "evidence": "No independent causal adjudication; observed errors/patterns may overlap", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\19534f55e62ab2f1\\result.json"}

完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/case_012.json)。

## case_013：unknown

任务 `file_context/pattern_matching`，协议 `qwen17_public10_v1`，条件 `identity`，官方成功 `False`。首个明确阻塞：`unknown`，第 `None` 轮。

- `unknown_final_cause`：{"tag": "unknown_final_cause", "turn": 6, "evidence_strength": "unknown", "causal_strength": "unknown", "evidence": "No independent causal adjudication; observed errors/patterns may overlap", "source_path": "results\\phase3\\exp17\\qwen17_public10_v1\\trials\\1a7d181044525981\\result.json"}

完整逐轮证据与源SHA：[原始案例](../../results/phase4/exp21_audit/raw150_v2/cases/case_013.json)。
