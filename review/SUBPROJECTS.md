# 历史实验与独立框架证据

返回 [研究进度](STATUS.md)。下列实验与根目录的合成 Mock 测试分开计数。编号沿用各子项目的定义。历史运行没有统一的 Git 提交，版本以当次配置、源码 SHA-256 和归档为准。原始日志中的主机路径只描述当时的运行环境。

## 历史信息是否改变路由和执行？

先读 [Phase IV 总报告](../mcp-routing-inertia/reports/phase4/EXPERIMENT_REPORT.md) 和 [结论边界](../mcp-routing-inertia/reports/phase4/RESEARCH_FINDINGS.md)。Dynamic 跨工具组出现净收益，历史身份普遍损害路由的假设缺乏支持。离线参考动作匹配不能证明实际执行受损或恢复。

| 实验 | 复核入口 |
|---|---|
| Exp19，700 步、469 个任务 | [冻结配置](../mcp-routing-inertia/configs/phase4_frozen_v1.json) · [输入、映射、标签](../mcp-routing-inertia/data/processed/phase4/exp19/) · [Qwen 原始输出与版本](../mcp-routing-inertia/results/phase4/exp19/qwen3_8b/formal700_v1/) · [Mistral 原始输出与版本](../mcp-routing-inertia/results/phase4/exp19/mistral7b_v03/formal700_v1/) · [汇总](../mcp-routing-inertia/results/phase4/exp19/analysis_v1/summary.csv) · [Holm 校正](../mcp-routing-inertia/results/phase4/exp19/analysis_v1/primary_holm.csv) |
| Exp20，候选替换与下一动作 | [L0 候选与菜单](../mcp-routing-inertia/results/phase4/exp20/natural_visibility_v1/) · [L1 输入](../mcp-routing-inertia/data/processed/phase4/exp20_l1/) · [51 任务、255 次预测与分组表](../mcp-routing-inertia/results/phase4/exp20_l1/analysis_v1/) |
| Exp21，执行门槛 | [150 次旧试验审计修订版](../mcp-routing-inertia/results/phase4/exp21_audit/raw150_v2/) · [新开发与回归轨迹](../mcp-routing-inertia/results/phase4/exp21_baseline/) · [按预算和反馈分表](../mcp-routing-inertia/results/phase4/exp21_analysis/) · [实际执行参数索引](../mcp-routing-inertia/reports/phase4/effective_run_config_index.json)。AllTools 开发未过门槛，Exp20 L2/L3、Exp21-C 和新留出集未运行。 |
| Exp17 及 PCL 全工具复跑 | [旧协议轨迹](../mcp-routing-inertia/results/phase3/exp17/) · [30 条任务结果与判分说明](../mcp-routing-inertia/reports/phase3/PCL_ALLTOOLS_REPORT.md) · [冻结版本及配置](../mcp-routing-inertia/results/phase3/pcl_alltools/pcl_dev10_v1/run_config.json)。按最终 `result.json` 计，Qwen4、DeepSeek、GLM 各为 5/10、7/10、8/10，同一组十题。 |

**Exp19 独立复核。** 以 `formal700_metadata.json` 的 `job_id` 对齐每个模型的 `raw_outputs.jsonl`，把参考工具名映射为候选 ID，再核对前五名。每个模型 5,138 次生成对应 5,600 评价行。Cross 组按 E19-00、10、01、11 排列，每格 800 行。Qwen 命中 507、525、516、548 次，Mistral 命中 368、417、367、417 次。对两组身份差值取平均，分别为 +3.125 和 +6.1875 个百分点。可对照[独立复算记录](../mcp-routing-inertia/reports/phase4/exp19_independent_recomputation.json)与[原始输入输出哈希](../mcp-routing-inertia/results/phase4/exp19/analysis_v1/provenance.json)。两模型的实际推理代码与[推理脚本](../mcp-routing-inertia/scripts/phase4_infer.py)和[调度脚本](../mcp-routing-inertia/scripts/phase4_exp19_pipeline.py)对应，SHA-256 前缀分别为 `5623bc960e8b`、`8dcbe17490c3`。

**早期研究。** [Phase I](../mcp-routing-inertia/reports/EXPERIMENT_REPORT.md)包含 [Atlas](../mcp-routing-inertia/results/atlas_full_v2/) 和 [ToolRet](../mcp-routing-inertia/results/toolret_full/)。另见 [Phase II 报告](../mcp-routing-inertia/reports/phase2/EXPERIMENT_REPORT.md)与[结果](../mcp-routing-inertia/results/phase2/)、[Phase III 报告](../mcp-routing-inertia/reports/phase3/EXPERIMENT_REPORT.md)与[结果](../mcp-routing-inertia/results/phase3/)。动态基准优先看 [Exp16 资源受限版本](../mcp-routing-inertia/results/phase3/exp16_dynamic/main_v3_resource_bound/)。

## 独立 MCP-Universe 验证

[基准报告](../mcp-universe-lab/BENCHMARK_REPORT.md)逐次链接 Windows 六次运行和 DGX 一次复跑，共四个任务 ID。原条件、延长等待诊断和平台复跑分开看。财务题遇到外部服务错误，无法评价有行情数据时的能力。[Windows 证据](../mcp-universe-lab/evidence/)与 [DGX 证据](../mcp-universe-lab/evidence/dgx/)中的每个基准目录保留配置、菜单、工具轨迹与结果。另见 [API 协议](../mcp-universe-lab/API_COMPATIBILITY.md)与[框架流程](../mcp-universe-lab/FRAMEWORK_GUIDE.md)。

上游版本 `0df6c42717f2a618d34f5b271efd05be462b9e4d`。报告引用的[提示词](../mcp-universe-lab/upstream/mcpuniverse/agent/configs/function_call_prompt.j2)、[服务定义](../mcp-universe-lab/upstream/mcpuniverse/mcp/configs/server_list.json)、[文件验证器](../mcp-universe-lab/upstream/mcpuniverse/evaluator/mcpmark/filesystem/threestudio/requirements_completion/verify.py)等共 34 个文件含[许可证](../mcp-universe-lab/upstream/LICENSE.txt)，已逐字节对照本机固定归档。完整源码及运行时需按[部署记录](../mcp-universe-lab/DEPLOYMENT_REPORT.md)恢复。

## 审阅副本的限制

- 未纳入权重、模型缓存、原始数据集、历史沙箱副本和多数预处理数据。Exp19 可用已保存的输入、标签和响应核对命中率。若要逐字重建输入前缀，[原验证器](../mcp-routing-inertia/routing_inertia/phase4/verify_exp19.py)还需要未纳入的动态任务全集和分词器。合并版输出约 93 MB、输入审计约 57 MB，分模型输出和输入清单另存。
- 早期部分 CSV、输入审计、逐样本 JSONL 和 ToolRet 全量排名体积过大。查[历史文件大小及哈希](../mcp-routing-inertia/reports/phase4/prior_artifact_hashes.json)可定位原件。汇总、保留的逐样本表和案例支持审阅，完整重跑仍需恢复相应数据。
- 网络诊断原件 `mcp-routing-inertia/reports/phase3/network_audit_v2.json` 含 Cookie，财务预检缓存含数据库，均排除。另见[下载诊断说明](../mcp-routing-inertia/reports/phase3/DGX_NETWORK_DIAGNOSIS.md)与[财务预检记录](../mcp-universe-lab/evidence/preflight-20261210T025939335832Z-yfinance_task_0001-DeepSeek-V4-Pro/finance-preflight.json)。
