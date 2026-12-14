# Phase 3 MCPMark 鹏城 API 全工具复跑

本入口使用原 Exp17 的十个公开文件系统任务、官方 Node MCP server、官方验证器及已封存的原生 v3 首轮提示与全工具菜单。运行范围固定为 Qwen4-35B-A3B、DeepSeek-V4-Pro、GLM-5.3 各十题。运行过程中以 OpenAI-compatible Chat Completions 替换本地推理服务。原 Phase 3 入口和历史结果均可独立使用。

[本轮正式报告](reports/phase3/PCL_ALLTOOLS_REPORT.md) · [本轮封存记录](results/phase3/pcl_alltools/pcl_dev10_v1/)

## 本机运行

以下命令在上一级 `Agent-MCP` 工作区根目录执行。父项目的 Python 3.11 环境提供锁定的 MCP v1 和 OpenAI SDK，子项目已安装的 `tokenizers` 和 `jinja2` 及缓存的 Qwen3 tokenizer 用于重放历史上下文预算。无需加载模型权重。Windows Node 与 filesystem server 使用 `scripts/phase3_pcl_npm/package-lock.json`，当前机器已有缓存；重建命令为 `./.venv/Scripts/python.exe mcp-routing-inertia/scripts/phase3_pcl_assets.py --install-runtime`。

```powershell
# 离线检查，使用 MockTransport
$pclTests = (Get-ChildItem mcp-routing-inertia/tests/test_phase3_pcl_*.py).FullName
./.venv/Scripts/python.exe -m pytest -q @pclTests

# 在 PCL_API_KEY 环境变量已配置的终端发起新的真实运行
./.venv/Scripts/python.exe mcp-routing-inertia/scripts/phase3_pcl_longpath.py run --allow-real --concurrency 2 --name my_dev10

# 使用同名运行及原并发配置续跑
./.venv/Scripts/python.exe mcp-routing-inertia/scripts/phase3_pcl_longpath.py run --allow-real --concurrency 2 --name my_dev10 --resume
```

断点粒度为“模型 × 任务”。已结算的任务跳过；进程中断在某一题中途时，该次轨迹和沙箱保留，下一次从干净模板开始该题。需要对已记录的 API 或基础设施异常重开一次任务时，在 `--resume` 后加 `--retry-errors`。每次尝试的原始轨迹均保留。进程锁、配置和源码哈希用于避免同时占用同一运行目录或混合条件。

`run_config.json` 顶层的 `models`、`conditions` 和 `base_url` 描述实际运行条件。`budget` 中完整保留了 DGX 配置快照，其中的旧执行器名称和五组条件用于追溯配对来源。各次实际请求和网关返回的模型标识可在 `model.jsonl` 对照。

## 检查与报告

在运行结束后，按顺序执行以下离线命令。保留模型终态的沙箱可用于核实判分，无需再次请求模型。

```powershell
$runDir = 'mcp-routing-inertia/results/phase3/pcl_alltools/my_dev10'
./.venv/Scripts/python.exe mcp-routing-inertia/scripts/phase3_pcl_adjudicate.py $runDir --apply
./.venv/Scripts/python.exe mcp-routing-inertia/scripts/phase3_pcl_report.py $runDir
```

每个模型及历史 trial ID 下的 `result.json` 是该任务的最终记录。对应 `attempt_*` 包含完整请求与脱敏响应（`model.jsonl`）、实际 MCP 请求与响应（`mcp_wire.jsonl`）、派发参数、模型可见的工具反馈、预算裁剪、沙箱及验证器输出。官方工具端点仅能操作该 trial 的公开模板副本，收到的文件路径由原始 DGX 绝对路径映射到本机独立目录。模型凭据仅由 API 客户端读取，MCP server 和验证器使用独立的子进程环境。
