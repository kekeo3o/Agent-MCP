# DGX 部署与恢复

当前 DGX 工作目录为 `~/txk/projects/MCP-Universe/release-0df6c427-20261210a`。2026-12-10 的验证按以下顺序进行。

1. 核对 Phase III、IV 留存的 SSH 主机指纹，验证迁移包白名单和归档摘要。初次非交互公钥登录及首次迁移返回 `Permission denied (publickey,password)`，当时在远端写入前退出。[SSH 预检](logs/dgx-preflight.txt) · [本地包校验](logs/dgx-migration-offline.txt) · [首次迁移尝试](logs/dgx-deploy-attempt.txt)
2. 后续密码认证成功，建立上述独立 release。DGX 系统标识为 Ubuntu 20.04.6，实测 glibc 2.35、Python 3.11.14，具备 GCC、G++ 及 Python.h。项目外的用户私有凭据文件已配置为 0600。
3. 从 DGX 直连实验室 HTTPS 端点，通过 TLS 验证及 API 鉴权。`GET /v1/models` 返回 HTTP 200，目录含 23 个模型 ID。远端依赖安装、stdio 及模型任务单独验证。[DGX API 目录](logs/dgx-catalog.json) · [部署记录](DEPLOYMENT_REPORT.md)

正式验收时，远端离线安装、`pip check`、5 个上游测试、无模型的真实双 Server 测试和 GLM 跨 Server 联调均成功。DeepSeek 亦通过 MCPMark 文件验证。现有 release 可直接启动。[安装验收](logs/dgx-deployment-state.json) · [官方试验](BENCHMARK_REPORT.md) · [启动命令](QUICK_START.md)

## 从 Windows 创建另一个独立 release

从 `mcp-universe-lab` 目录启动。第一条仅做离线验证，会临时打包白名单文件并校验；第二条需要已对 `pcl` 账户授权的 SSH 身份。若使用指定身份，可在第二条后追加 `--identity C:\path\to\identity`。若该账户只允许交互式登录，可在终端追加 `--interactive-auth`，由 OpenSSH 在本地终端提示输入 SSH 登录凭据。多条独立 SSH 连接可能多次提示。

```powershell
.\.venv\Scripts\python.exe .\scripts\migrate_dgx.py
.\.venv\Scripts\python.exe .\scripts\migrate_dgx.py --apply
```

迁移目标固定为 `pcl@192.168.204.54`。脚本将 Phase III、IV 记录的 ED25519 SHA-256 与 `cache/host-scanned` 中的公钥重新比对。每次 SSH 连接只接受该公钥；密钥指纹为 `SHA256:1MJiUjJrfMA7qUTQM9Qa6cD3RdpJjEAk3RCfM+yf8a8`。执行需保留本地工作区原有的两份指纹记录。[Phase III](../mcp-routing-inertia/reports/phase3/ssh_host_fingerprint.json) · [Phase IV](../mcp-routing-inertia/reports/phase4/ssh_host_fingerprint.json)

脚本在 `~/txk/projects/MCP-Universe/` 下新建唯一的 `release-0df6c427-…` 目录并打印路径，后续命令使用这个实际路径。传输白名单包括固定提交的 MCP-Universe、MCPMark 子模块、ThreeStudio 数据和 Linux Node 归档，可执行脚本、配置、Linux 依赖锁及 npm lock。官方归档与数据的 SHA-256 和逐项名单在脚本中。上传后复核整个包的 SHA-256。Windows venv、历史结果、原始日志及整个 workspace 均不参与打包。[迁移入口与白名单](scripts/migrate_dgx.py)

脚本从本机 `~/.config/mcp-universe-pcl/.env` 提取 `PCL_API_KEY`，通过单独的已验证 SSH 连接的标准输入传输。DGX 用户私有目录为 `~/txk/.config/mcp-universe-pcl/`，权限 0700，文件 `.env` 权限 0600。若同名文件已存在，只接受当前账户所有、权限正确且内容相同的普通文件。不同凭据或权限冲突将中止，保留原文件。模型驱动通过 `MCP_UNIVERSE_PCL_ENV` 或其 Unix 默认路径读取。部署脚本仅运行无模型的 smoke 和离线测试。

## Linux 安装与恢复

安装器使用 Python 3.11 创建当前 release 的 `.venv`。检索顺序为 `DGX_PYTHON`、PATH 的 `python3.11` 和旧环境的 Python 3.11 可执行文件；安装目标始终为该 release 的 venv。运行时依赖锁面向 x86-64/glibc 2.35，含官方 `mathutils==3.3.0`。本地已用 uv 0.9.13、官方 pyproject 与本项目的测试/服务依赖，在 Python 3.11.14 目标上完成解析。实际 Linux 安装仍可能需要现有 C/C++ 工具链及 PyPI、npm 网络。Linux Node 22.16.0 归档在本地已按发行方 SHA-256 核验，随包迁移。[Linux 锁](configs/requirements-dgx-py311.lock) · [Linux 安装器](scripts/setup_dgx.sh) · [Node 官方摘要](https://nodejs.org/dist/v22.16.0/SHASUMS256.txt)

当前 release 可用以下命令恢复。安装器会在该独立 release 下按 lock 重新安装 npm 依赖，应在该 release 的安装进程和 Agent 退出后执行。使用离线依赖包时，按部署记录中的离线参数运行第二条命令。[Linux 离线包与安装](DEPLOYMENT_REPORT.md)

```bash
cd ~/txk/projects/MCP-Universe/release-0df6c427-20261210a
bash scripts/setup_dgx.sh
export PATH="$PWD/runtime/node/bin:$PATH"
export MCP_UNIVERSE_PCL_ENV="$HOME/txk/.config/mcp-universe-pcl/.env"
.venv/bin/python scripts/server_smoke.py
.venv/bin/python scripts/api_probe.py --allow-real --catalog-only
```

`server_smoke.py` 核验跨 Server 文件读写和计算，`--catalog-only` 可重复检查 DGX 到实验室 API 的鉴权与连接。安装器把 Linux 实际依赖版本留在 `logs/linux-freeze-*.txt`，Server 轨迹留在 `logs/trial-*-servers.json`。[运行说明](QUICK_START.md)
