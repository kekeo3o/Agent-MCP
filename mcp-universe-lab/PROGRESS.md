# 部署状态与恢复入口

更新日期为 2026-12-10，北京时间。Windows 工作目录为 `Agent-MCP/mcp-universe-lab/`，DGX 目录为 `~/txk/projects/MCP-Universe/release-0df6c427-20261210a/`。两处官方源码均取自 `0df6c42717f2a618d34f5b271efd05be462b9e4d`。

| 工作项 | 可核对的状态 |
|---|---|
| Windows | CPython 3.11.14 独立 venv、Node 22.16.0、官方框架、Filesystem 与 Calculator 已部署。空白环境复建也通过。 |
| DGX 登录和凭据 | 主机指纹核对成功，已在上述 release 安装。凭据存于 `~/txk/.config/mcp-universe-pcl/.env`，服务器返回属主 pcl、权限 0600。Windows 私有目录的 ACL 亦已实查。 |
| 模型网关 | 两台主机使用相同 Base URL，鉴权可见 23 个模型。Windows 的 DeepSeek 与 GLM 各完成四种协议会话。 |
| Windows 功能与基准 | 已验证真实模型跨两个 stdio 服务调用。官方基准累计 4 题、6 次运行，包括独立标记的超时诊断条件。 |
| DGX 功能与基准 | 离线安装和 pip check 成功，5 个上游测试通过。GLM 完成真实跨 Server 链，DeepSeek 在同一时间预算诊断条件下也通过 MCPMark 官方文件验证器。 |
| 旧项目回归 | 上级项目 `python -m pytest -q` 为 10 passed，1 个已有缓存目录权限警告。独立框架运行的权限、配置与追踪测试为 8 passed。 |

[部署与版本锁](DEPLOYMENT_REPORT.md) · [API 测试](API_COMPATIBILITY.md) · [官方基准与失败归因](BENCHMARK_REPORT.md) · [框架执行逻辑](FRAMEWORK_GUIDE.md) · [上级回归日志](logs/parent-pytest.txt) · [独立框架离线测试](logs/upstream-final-pytest.txt)

DGX 端的原生试验目录是 release 下的 `evidence/`。本机将其原始结果和安装、运行日志校验后归档到 `evidence/dgx/`。两个平台均有可复用的模型凭据与环境，后续运行可直接使用快速启动中的现有目录。[DGX 实验归档](evidence/dgx/) · [远端归档校验值](logs/dgx-trials.sha256)

## 从哪里继续

- 日常使用从快速启动中的无推理双 Server 测试开始。运行官方任务可明确选择默认等待条件，或追加 `--long-timeout` 复现已记录的 180 秒等待、165 秒 SDK 超时、禁用重试的诊断条件。切换条件会生成新结果目录。[Windows 与 DGX 快速启动](QUICK_START.md)
- 恢复 MCPMark 时，Windows 的 `scripts/prepare_mcpmark.py` 可重新校验 gitlink 与完整 ThreeStudio 夹具。DGX release 已包含固定归档及框架、Linux 依赖锁和 Node 运行时。重新运行安装脚本前应让当前 release 的试次结束，避免替换活动进程依赖。[DGX 迁移与安装](DGX_MIGRATION.md)
- 官方财务题依赖外部行情服务。本机运行遇到 CA 路径错误，修复证书访问后又遇到 Yahoo 限流。启动器保留无模型的行情预检，正式结果已从有效模型能力样本中排除。[财务预检](evidence/preflight-20261210T025939335832Z-yfinance_task_0001-DeepSeek-V4-Pro/finance-preflight.json)
- 网关未披露精确权重快照、上下文硬上限或未返回请求的账单。跨条件比较可用已记录的模型别名、指纹、参数、用量和原始请求。旧项目的封存 holdout 本次未使用。
