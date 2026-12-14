# MCPMark Phase 3 鹏城 API 全工具基线

实验面板含 10 个相同的公开文件系统任务、3 个指定模型，每个模型和任务只计一次。当前有 30/30 条最终记录。完成判定采用各任务官方验证器的退出码。

| 模型 | 已有记录 / 计划 | 成功 / 可判分 | 验证失败 | 基础设施中断或未判分 | 待记录 | 相对 8B v3 新增成功 / 丢失成功¹ |
|---|---:|---:|---:|---:|---:|---:|
| Qwen4-35B-A3B | 10/10 | 5/10 | 5 | 0 | 0 | 3 / 0 |
| DeepSeek-V4-Pro | 10/10 | 7/10 | 3 | 0 | 0 | 5 / 0 |
| GLM-5.3 | 10/10 | 8/10 | 2 | 0 | 0 | 6 / 0 |

¹ 只在本轮有官方判分的同一任务上与 v3 配对。30 次运行对应 10 道题；同题的三个模型共享问题和初态，部分类别还共享文件模板。

## 历史全工具基线

| 执行器 / 协议 | 成功 / 任务 | 实际工具调用 | 工具错误 | 完全重复调用 | 无效动作 | 触及轮数或调用上限的任务 |
|---|---:|---:|---:|---:|---:|---:|
| [1.7B v1](../../results/phase3/exp17/qwen17_public10_v1/per_sample_results.json) | 0/10 | 248 | 120 | 228 | 0 | 8 |
| [8B v2](../../results/phase3/exp17/qwen8b_public10_v2/per_sample_results.json) | 0/10 | 232 | 105 | 211 | 1 | 7 |
| [8B 原生 v3](../../results/phase3/exp17/qwen8b_native_public10_v3/parallel_per_sample_results.json) | 2/10 | 87 | 2 | 8 | 38 | 2 |

1.7B v1 使用 Windows RTX 2060 上的 llama.cpp 模型并通过 SSH 连接，两个 8B 条件使用 DGX 上的 Qwen3-8B。v1 和 v2 的全工具完成数都为零。两组均出现大量完全重复调用和工具错误，完整菜单仍不足以保障执行。v2 放宽了一层 JSON 参数解码；v3 改用模型原生工具模板后，成功完成 `student_database/recommender_name`、`file_property/txt_merging`。

v3 的配置为 14 个文件系统工具加 1 个虚拟重检索工具、最多 45 轮、30 次实际调用、3 次重检索、每轮最多输出 1,024 tokens、上下文 8,192 tokens、模型可见的单次工具结果最多 1,800 字符。原始任务、工具定义、按任务恢复的初态及官方验证器构成配对比较的依据。模型、推理后端与分词模板随 API 切换而改变；即使标称预算相同，不同分词器和平台默认推理行为也会改变实际可用上下文及输出。 [原生 v3 配置](../../results/phase3/exp17/qwen8b_native_public10_v3/run_config.json) · [历史协议和执行诊断](AGENT_EXECUTION_REPORT.md)

## 控制变量与兼容差异

PCL 执行器从同一任务的 v3 首轮请求直接复用 system、user 和按原顺序排列的 15 项工具，按文件 SHA-256 核验初始状态。对每个首轮输入使用旧 Qwen tokenizer 与工具模板重算 Token 数，与历史记录一致才启动试验。后续按该分词器的预算逐组移除最旧的完整调用/返回批次。模型看到原有 POSIX 根目录，控制器将根内路径映射到本地隔离副本。宿主从 Linux 变为 Windows，路径解析、错误消息或目录遍历顺序可能不同。

**一项影响参数选择的历史限制。** 逐题核查 1.7B v1、8B v2 和原生 v3 的全部 30 份 AllTools 发现记录，每份 14 个文件系统函数中都有 13 个的 `parameters` 仅含 JSON Schema 版本声明，未列出参数名、类型和必填字段；余下的 `list_allowed_directories` 本身无需参数。PCL 模型收到的菜单保留了这项缺口。工具描述仍可用于选择动作；猜错参数会在实际执行时表现为工具错误。须结合具体错误检查这一解释，不能把所有验证失败归因于 Schema。 [输入复用与上下文计算](../../scripts/phase3_pcl_reference.py)

## 同题完成矩阵

| Phase 3 任务 | DGX 8B 原生 v3 | Qwen4-35B-A3B | DeepSeek-V4-Pro | GLM-5.3 |
|---|---:|---:|---:|---:|
| file_context/file_splitting | 失败 | 失败 | 失败 | 失败 |
| file_context/pattern_matching | 失败 | 失败 | 通过 | 通过 |
| file_context/uppercase | 失败 | 失败 | 失败 | 通过 |
| file_property/largest_rename | 失败 | 通过 | 通过 | 通过 |
| file_property/txt_merging | 通过 | 通过 | 通过 | 通过 |
| folder_structure/structure_analysis | 失败 | 通过 | 失败 | 失败 |
| legal_document/file_reorganize | 失败 | 通过 | 通过 | 通过 |
| papers/papers_counting | 失败 | 失败 | 通过 | 通过 |
| student_database/duplicate_name | 失败 | 失败 | 通过 | 通过 |
| student_database/recommender_name | 通过 | 通过 | 通过 | 通过 |

本次配置的任务并发为 2，API 请求超时 120 秒，每轮瞬时错误最多尝试 3 次，工具调用超时 60 秒，验证器超时 45 秒。模型 ID 固定，重试不会重放已执行的工具调用。已完成任务按结果文件跳过，中断任务从干净初态另建 attempt；下表的用量与耗时来自计入判分的当次或最后一次尝试，不含被替代的旧尝试。 [本次冻结配置](../../results/phase3/pcl_alltools/pcl_dev10_v1/run_config.json)

有 3 个模型–任务组合首次在 Windows 解包深层路径时中断，这些尝试的模型请求数与工具派发数均为零。保留原始异常轨迹后，使用 Windows 扩展路径重建同一模板，重新核验所有文件哈希，再用原模型、模型可见路径和官方验证器补跑。 [宿主路径修订与对应任务](../../results/phase3/pcl_alltools/pcl_dev10_v1/longpath_amendment_20261210T020058316211Z.json)

## 每个执行器的停止与失败分布

| 模型 | 有结果任务 | 调用 / 失败 / 完全重复 | 格式或无效动作 | API 失败尝试 | 有记录的中止原因 | 决策错误记录 | 单任务耗时中位数（秒） |
|---|---:|---:|---:|---:|---|---|---:|
| Qwen4-35B-A3B | 10 | 121 / 18 / 2 | 0 | 0 | model_final × 10 | model_stopped_with_unmet_task × 4 | 25.0 |
| DeepSeek-V4-Pro | 10 | 122 / 7 / 9 | 66 | 0 | model_final × 7、max_steps × 2、tool_call_limit × 1 | model_stopped_with_unmet_task × 1 | 70.8 |
| GLM-5.3 | 10 | 143 / 14 / 6 | 18 | 0 | model_final × 9、tool_call_limit × 1 | path_outside_fixture × 1、model_stopped_with_unmet_task × 1 | 49.2 |

`model_stopped_with_unmet_task` 表示模型给出最终回答时官方验证仍有未满足项。控制器遇到无结构化调用的有效文字就会停止；上游达到长度上限也可能触发这条路径。此标签不能单独证明模型主动结束，也不能定位首次错误。

### 官方验证器异常的离线复核

有 1 条结果从“未判分”更正为“验证失败”。在 `file_context/file_splitting` 上，官方验证器先明确报告必需的 split 目录缺失，随后遍历同一缺失目录，引发 FileNotFoundError 并以 1 退出。运行器起初把带 traceback 的退出统一计作基础设施错误。复核逐项对照初始哈希、最终文件系统、模型/API 终态、官方输出和原退出码，只更新任务级 result.json。本报告使用更正后的判分；原始 attempt/outcome.json 和协调器的运行结束快照仍记录原判。 [复核程序](../../scripts/phase3_pcl_adjudicate.py)

| 模型 | 还原的控制器停止 | 服务端 finish_reason | 原始证据 |
|---|---|---|---|
| Qwen4-35B-A3B | model_final | length | [原判](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/6d0075d858961a57/attempt_001/outcome.json) · [官方 stdout](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/6d0075d858961a57/attempt_001/verifier_stdout.log) · [官方 stderr](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/6d0075d858961a57/attempt_001/verifier_stderr.log) · [更正记录](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/6d0075d858961a57/result.json) |

## 逐任务执行

点击任务名打开结果，点击轨迹可查完整请求、原生调用和官方验证。API 失败尝试可经重试恢复；过程错误与最终是否通过分别统计。Token 只累计服务端返回的 usage；“+?” 表示至少一次响应缺少 usage，所列为已知部分。

### Qwen4-35B-A3B

| 任务 | 判定 | 验证器退出码 | 调用 / 工具错误 | 格式或无效动作 | API 失败尝试 | 决策错误记录 | 输入 / 输出 Token | 秒 | 停止 / 失败说明 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| [papers/papers_counting](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/da622e3912e7241d/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/da622e3912e7241d/attempt_001) | 验证失败 | 1 | 5 / 1 | 0 | 0 | 1 | 20350 / 1626 | 26.2 | model_final / official_verifier_failed。验证器：File 'count.txt' not found |
| [folder_structure/structure_analysis](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/d136b837dbf6c980/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/d136b837dbf6c980/attempt_002) | 通过 | 0 | 10 / 1 | 0 | 0 | 0 | 27695 / 1891 | 29.8 | model_final |
| [file_context/file_splitting](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/6d0075d858961a57/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/6d0075d858961a57/attempt_001) | 验证失败 | 1 | 5 / 1 | 0 | 0 | 0 | 11411 / 1354 | 20.8 | model_final / official_verifier_failed_missing_split_directory。验证器：Directory 'split' not found |
| [student_database/recommender_name](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/8147aea97c07293a/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/8147aea97c07293a/attempt_001) | 通过 | 0 | 6 / 2 | 0 | 0 | 0 | 16307 / 568 | 12.3 | model_final |
| [student_database/duplicate_name](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/5a1e109da8b0550b/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/5a1e109da8b0550b/attempt_001) | 验证失败 | 1 | 29 / 0 | 0 | 0 | 1 | 40026 / 5225 | 71.8 | model_final / official_verifier_failed。验证器：File 'namesake.txt' not found |
| [legal_document/file_reorganize](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/e7a706d35534c52b/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/e7a706d35534c52b/attempt_001) | 通过 | 0 | 12 / 3 | 0 | 0 | 0 | 47737 / 2786 | 39.3 | model_final |
| [file_context/pattern_matching](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/ed4ab1c45d8d4b3d/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/ed4ab1c45d8d4b3d/attempt_001) | 验证失败 | 1 | 26 / 4 | 0 | 0 | 1 | 38563 / 3740 | 46.5 | model_final / official_verifier_failed。验证器：File 'answer.txt' not found |
| [file_property/txt_merging](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/649348325796acde/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/649348325796acde/attempt_001) | 通过 | 0 | 7 / 1 | 0 | 0 | 0 | 17303 / 1378 | 19.8 | model_final |
| [file_property/largest_rename](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/d4ba192bb0146ed2/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/d4ba192bb0146ed2/attempt_001) | 通过 | 0 | 5 / 2 | 0 | 0 | 0 | 13555 / 597 | 11.2 | model_final |
| [file_context/uppercase](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/f7545afd9a52fd58/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/Qwen4-35B-A3B/f7545afd9a52fd58/attempt_001) | 验证失败 | 1 | 16 / 3 | 0 | 0 | 1 | 25904 / 1803 | 23.8 | model_final / official_verifier_failed。验证器：File 'file_01.txt' content is not properly converted to uppercase |

### DeepSeek-V4-Pro

| 任务 | 判定 | 验证器退出码 | 调用 / 工具错误 | 格式或无效动作 | API 失败尝试 | 决策错误记录 | 输入 / 输出 Token | 秒 | 停止 / 失败说明 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| [papers/papers_counting](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/da622e3912e7241d/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/da622e3912e7241d/attempt_001) | 通过 | 0 | 7 / 1 | 1 | 0 | 0 | 31864 / 4676 | 163.8 | model_final |
| [folder_structure/structure_analysis](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/d136b837dbf6c980/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/d136b837dbf6c980/attempt_002) | 验证失败 | 1 | 30 / 0 | 0 | 0 | 0 | 33207 / 4468 | 157.8 | tool_call_limit / official_verifier_failed。验证器：File 'structure_analysis.txt' not found |
| [file_context/file_splitting](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/6d0075d858961a57/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/6d0075d858961a57/attempt_001) | 验证失败 | 1 | 22 / 3 | 31 | 0 | 0 | 209979 / 39742 | 1404.7 | max_steps / official_verifier_failed。验证器：File lengths differ by more than 30 characters: 727 |
| [student_database/recommender_name](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/8147aea97c07293a/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/8147aea97c07293a/attempt_001) | 通过 | 0 | 3 / 0 | 0 | 0 | 0 | 9996 / 519 | 24.2 | model_final |
| [student_database/duplicate_name](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/5a1e109da8b0550b/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/5a1e109da8b0550b/attempt_001) | 通过 | 0 | 7 / 0 | 0 | 0 | 0 | 22278 / 1856 | 68.7 | model_final |
| [legal_document/file_reorganize](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/e7a706d35534c52b/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/e7a706d35534c52b/attempt_001) | 通过 | 0 | 4 / 0 | 0 | 0 | 0 | 11878 / 1028 | 40.8 | model_final |
| [file_context/pattern_matching](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/ed4ab1c45d8d4b3d/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/ed4ab1c45d8d4b3d/attempt_001) | 通过 | 0 | 27 / 3 | 34 | 0 | 0 | 245549 / 40405 | 1408.3 | max_steps |
| [file_property/txt_merging](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/649348325796acde/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/649348325796acde/attempt_001) | 通过 | 0 | 5 / 0 | 0 | 0 | 0 | 18186 / 1485 | 63.3 | model_final |
| [file_property/largest_rename](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/d4ba192bb0146ed2/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/d4ba192bb0146ed2/attempt_001) | 通过 | 0 | 7 / 0 | 0 | 0 | 0 | 15421 / 1052 | 44.3 | model_final |
| [file_context/uppercase](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/f7545afd9a52fd58/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/DeepSeek-V4-Pro/f7545afd9a52fd58/attempt_001) | 验证失败 | 1 | 10 / 0 | 0 | 0 | 1 | 18863 / 1904 | 72.9 | model_final / official_verifier_failed。验证器：File 'file_01.txt' content is not properly converted to uppercase |

### GLM-5.3

| 任务 | 判定 | 验证器退出码 | 调用 / 工具错误 | 格式或无效动作 | API 失败尝试 | 决策错误记录 | 输入 / 输出 Token | 秒 | 停止 / 失败说明 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| [papers/papers_counting](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/da622e3912e7241d/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/da622e3912e7241d/attempt_001) | 通过 | 0 | 7 / 0 | 2 | 0 | 0 | 28738 / 2880 | 101.4 | model_final |
| [folder_structure/structure_analysis](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/d136b837dbf6c980/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/d136b837dbf6c980/attempt_002) | 验证失败 | 1 | 30 / 0 | 0 | 0 | 0 | 22036 / 3173 | 50.1 | tool_call_limit / official_verifier_failed。验证器：File 'structure_analysis.txt' not found |
| [file_context/file_splitting](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/6d0075d858961a57/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/6d0075d858961a57/attempt_001) | 验证失败 | 1 | 9 / 0 | 10 | 0 | 1 | 47510 / 11601 | 202.9 | model_final / official_verifier_failed。验证器：Concatenated content does not match original file |
| [student_database/recommender_name](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/8147aea97c07293a/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/8147aea97c07293a/attempt_001) | 通过 | 0 | 6 / 0 | 0 | 0 | 0 | 18859 / 774 | 21.5 | model_final |
| [student_database/duplicate_name](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/5a1e109da8b0550b/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/5a1e109da8b0550b/attempt_001) | 通过 | 0 | 10 / 2 | 0 | 0 | 1 | 26293 / 1447 | 34.9 | model_final |
| [legal_document/file_reorganize](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/e7a706d35534c52b/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/e7a706d35534c52b/attempt_001) | 通过 | 0 | 17 / 5 | 0 | 0 | 0 | 42745 / 2466 | 58.0 | model_final |
| [file_context/pattern_matching](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/ed4ab1c45d8d4b3d/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/ed4ab1c45d8d4b3d/attempt_001) | 通过 | 0 | 29 / 4 | 6 | 0 | 0 | 152849 / 11201 | 278.8 | model_final |
| [file_property/txt_merging](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/649348325796acde/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/649348325796acde/attempt_001) | 通过 | 0 | 8 / 1 | 0 | 0 | 0 | 16617 / 1353 | 29.5 | model_final |
| [file_property/largest_rename](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/d4ba192bb0146ed2/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/d4ba192bb0146ed2/attempt_001) | 通过 | 0 | 6 / 0 | 0 | 0 | 0 | 10695 / 657 | 16.6 | model_final |
| [file_context/uppercase](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/f7545afd9a52fd58/result.json) · [轨迹](../../results/phase3/pcl_alltools/pcl_dev10_v1/GLM-5.3/f7545afd9a52fd58/attempt_001) | 通过 | 0 | 21 / 2 | 0 | 0 | 0 | 19774 / 2146 | 48.3 | model_final |

## 轨迹复核与失败证据

每个任务按最终 result.json 指向的 attempt 计一次。以下工具派发由 MCP JSON-RPC 的 tools/call 独立重计，Token 从服务端原始响应的 usage 重计。

| 模型 | 任务 | MCP 派发 / 工具报错 | 输入 / 输出 / 总 Token | API 重试 / 失败尝试 | usage 缺失 / 不完整 |
|---|---:|---:|---:|---:|---:|
| Qwen4-35B-A3B | 10 | 121 / 18 | 258,851 / 20,968 / 279,819 | 0 / 0 | 0 / 0 |
| DeepSeek-V4-Pro | 10 | 122 / 7 | 617,221 / 97,135 / 714,356 | 0 / 0 | 0 / 0 |
| GLM-5.3 | 10 | 143 / 14 | 386,116 / 37,698 / 423,814 | 0 / 0 | 0 / 0 |

各最终记录的工具派发顺序和参数、工具错误数、模型生成轮数、API 错误与用量汇总均与对应原始日志一致。

| 模型 | length 响应 | 无工具调用响应 length / stop | 因无调用结束的任务 length / stop | 观测裁剪次数 / 涉及任务 | 删减历史的模型轮次 / 涉及任务 |
|---|---:|---:|---:|---:|---:|
| Qwen4-35B-A3B | 5 | 4 / 6 | 4 / 6 | 12 / 5 | 3 / 1 |
| DeepSeek-V4-Pro | 66 | 66 / 7 | 0 / 7 | 7 / 4 | 2 / 1 |
| GLM-5.3 | 20 | 18 / 9 | 0 / 9 | 9 / 5 | 0 / 0 |

其中，达到长度上限且没有可见答复或原生调用的响应次数为 Qwen4-35B-A3B 0 次、DeepSeek-V4-Pro 66 次、GLM-5.3 18 次。本轮对空答复且无调用的批次记录格式错误并给一次原协议反馈后进入下一轮，仍受 45 轮总预算约束。历史 v3 在本地模板关闭 thinking；本轮网关使用各端点的默认推理设置，共享 1,024 Token 输出上限。

length 指服务端标记输出达到长度上限。只有控制器以 model_final 退出的任务才计入第三项。1,800 字符限制作用于回传的单条工具观测；8,192 Token 限制会按完整交互组裁掉过往历史。一个任务可有多轮裁剪，原始任务和落盘轨迹均保留。

| 模型 | 工具返回的错误类别（次数） | 最终验证失败的首项提示（任务数） |
|---|---|---|
| Qwen4-35B-A3B | 参数 `path` 缺失或类型不符（要求 string） × 8、参数 `paths` 缺失或类型不符（要求 array） × 6、工具拒绝输入参数 × 3、参数 `source` 缺失或类型不符（要求 string） × 1 | 缺少验证器要求的文件或路径 × 4、内容或字段值不符 × 1 |
| DeepSeek-V4-Pro | 参数 `path` 缺失或类型不符（要求 string） × 6、参数 `paths` 缺失或类型不符（要求 array） × 1 | 验证器指出其他未满足项 × 1、缺少验证器要求的文件或路径 × 1、内容或字段值不符 × 1 |
| GLM-5.3 | 参数 `paths` 缺失或类型不符（要求 array） × 9、工具拒绝输入参数 × 5 | 内容或字段值不符 × 1、缺少验证器要求的文件或路径 × 1 |

### 同题对照：公共子串匹配

官方验证器检查最终 answer.txt 的文件名集合。下表将写入动作、原输入文件哈希和控制器停止原因与这一独立终态判分对照。

| 模型 | 模型轮数 | 写入或编辑成功的轮次（从 1 计） | answer.txt | 原有文件哈希 | 停止原因 | 官方判分 |
|---|---:|---|---|---|---|---|
| Qwen4-35B-A3B | 11 | 无 | 无 | 一致 | model_final | 未通过 |
| DeepSeek-V4-Pro | 45 | 36 | 有 | 一致 | max_steps | 通过 |
| GLM-5.3 | 36 | 34 | 有 | 一致 | model_final | 通过 |

错误类别只从实际工具错误响应提取。验证器按每个失败任务的第一条明确失败提示归类。同一次工具错误可能被后续动作纠正，终态差异本身不能定位首次错误决策。

## 是否推进路由对照

值得开展小规模配对路由对照。优先选 GLM-5.3，它在这十题上通过 8 题，全工具基线留有足够的已成功任务来观察菜单收缩后的损失。 用 DeepSeek-V4-Pro 复核跨家族结果。 各路由组沿用同一执行器、提示、参数 Schema 和预算，并保留全工具对照。若补齐缺失的参数 Schema，应先为新菜单单独建立全工具基线。

这里借用项目后续阶段的 6/10 工程参考线来给出开发建议。该参考线源于另一套开发任务，不构成本轮的预注册统计检验。本轮只实测 AllTools，无法估计菜单缩减、历史路由或其他策略的因果效果。失败归因以单次运行的调用、工具反馈和验证器日志为依据。对于只有终态不满足验证的样本，具体错误决策仍属未知。 [工程参考线的出处](../phase4/PREREGISTRATION.md)
