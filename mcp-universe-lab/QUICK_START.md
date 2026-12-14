# 快速启动

## DGX 已部署环境

登录实验室 DGX 的 `pcl` 账户，进入已部署的 release。下面前三条完成目录切换、依赖检查和真实双 Server 检查。最后两条访问鹏城 API，其中最后一条运行官方 MCPMark 验证器并产生推理用量。

```bash
cd ~/txk/projects/MCP-Universe/release-0df6c427-20261210a
.venv/bin/python -m pip check
.venv/bin/python scripts/server_smoke.py
.venv/bin/python scripts/api_probe.py --allow-real --catalog-only
.venv/bin/python scripts/run_benchmark.py --allow-real --long-timeout --task requirements_completion --model DeepSeek-V4-Pro
```

要复跑 GLM 跨 Server 联调，使用 `.venv/bin/python scripts/cross_server.py --allow-real --model GLM-5.3`。所有命令都从用户级私有配置读取凭据，Filesystem 只挂载该试次目录。工具运行时和 Linux venv 已随 release 部署。官方验证结果位于当前目录的 `evidence/`。

DGX 与 Windows 各保留一套交付文档。报告中指向 `../api_test/` 或 `../mcp-routing-inertia/` 的链接是原 Windows 工作区的历史资料。当前部署的配置、原始轨迹、验证器结果及脚本位于本项目目录。

## 本机启动

在 Windows 的 `Agent-MCP` 工作区根目录执行下列命令。所有 MCP-Universe 命令都使用独立解释器。首次检查只启动两个 stdio 子进程，约几秒后退出。

```powershell
Set-Location .\mcp-universe-lab
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
$env:PYTHONUTF8 = '1'
& $py scripts/server_smoke.py
```

当前密钥存于用户目录 `~/.config/mcp-universe-pcl/.env`，Windows ACL 只授予当前用户。启动脚本读取私有文件中的 `PCL_API_KEY`。如果通过环境注入同名变量，优先采用注入值。也可以通过 `MCP_UNIVERSE_PCL_ENV` 指向其他私有配置文件。无需激活虚拟环境或把密钥复制到项目。含密钥的 `.env` 与 `.env.*` 已列入忽略规则。

## API、模型切换和两台 Server 的联调

以下 `--allow-real` 命令访问实验室 API，最后三条示例会产生推理用量。可以按需要单独执行。

```powershell
& $py scripts/api_probe.py --allow-real --catalog-only
& $py scripts/api_probe.py --allow-real
& $py scripts/cross_server.py --allow-real --model GLM-5.3
& $py scripts/run_benchmark.py --allow-real --task weather_2 --model GLM-5.3
```

在 `configs/pcl.json` 的 `models` 列表中填入目录返回的精确 ID，再通过 `--model` 选择。协议探针使用整份列表，跨 Server 联调省略 `--model` 时取第一项。该配置的 `max_tokens` 用作协议探针的 `max_tokens`，在官方 Agent 模型层映射为 `max_completion_tokens`。更改模型、预算或模板后请保留为新实验条件。[当前配置](configs/pcl.json) · [模型覆盖](API_COMPATIBILITY.md)

## 官方基准与产物

已部署的环境可直接重跑 MCPMark。模型与任务分别指定，一次命令只跑一题。每次有新的结果目录、进程和任务夹具。下例会产生真实推理用量。

```powershell
& $py scripts/run_benchmark.py --help
& $py scripts/run_benchmark.py --allow-real --task requirements_completion --model DeepSeek-V4-Pro
& $py scripts/run_benchmark.py --allow-real --task requirements_completion --model GLM-5.3
```

运行生成 `evidence/bench-<UTC时间>-<任务>-<模型>/`。从 `summary.json` 看耗时、调用数和用量，从 `result.json` 查看官方 evaluator 的逐项判定和报错。`wire.json` 保存推理请求和网关原始响应，`trace.log` 保存 Agent 与工具交互，`task.json`、`benchmark.yaml`、`menus.json` 记录题目、配置与实际发现的工具。无正式判分的试验应结合错误或部分轨迹判读。[实际结果与覆盖](BENCHMARK_REPORT.md)

## 恢复 Windows 环境

同一工作区已有对应 CPython 3.11.14 和 uv。以下命令使用本项目锁文件及校验过的源码，重建独立环境和 Filesystem 运行时。新机器需通过 `-BootstrapPython` 与 `-Uv` 指向相应程序。MCPMark 还依赖固定版本的第三方源码和公开题目夹具。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
& .\.venv\Scripts\python.exe scripts/prepare_mcpmark.py
```

完整依赖范围和 MCPMark 准备入口见部署记录。再次迁移时可以本地离线检查归档，并创建新的 release。现有 DGX release 使用 `~/txk/.config/mcp-universe-pcl/.env`，权限为 0600。[部署报告](DEPLOYMENT_REPORT.md) · [DGX 迁移命令](DGX_MIGRATION.md) · [状态与恢复入口](PROGRESS.md)
