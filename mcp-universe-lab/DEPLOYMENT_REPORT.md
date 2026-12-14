# MCP-Universe 部署记录

截至 2026-12-10，DGX 和本地 Windows 的独立环境均已启动官方 MCP-Universe，使用 Filesystem 与 Calculator 完成真实 stdio 跨服务调用。两台主机均能直连鹏城 API，运行时均采用 API 推理。DGX 的依赖自检、双 Server 测试及框架源码校验均已通过。[DGX 安装验收](logs/dgx-deployment-state.json) · [DGX 实测目录](logs/dgx-catalog.json)

## 版本与来源

| 组件 | 实际部署版本或证据 |
| --- | --- |
| MCP-Universe | 官方 main 快照 `0df6c42717f2a618d34f5b271efd05be462b9e4d`，包版本 1.1.3 |
| 源码完整性 | 官方 codeload ZIP SHA-256 `dd1f7da1b4b3358346f63aab08f0f72aeb830f60b237919956befea44b363582`，解压后核对原包 1,369 个文件全部一致。ZIP 不含 Git 历史或子模块内容 |
| 操作系统 | Windows 11 家庭中文版，10.0.26200，x86-64 |
| Python 与安装器 | CPython 3.11.14，uv 0.9.13，环境在 `.venv/`，关闭系统 site-packages。基础解释器只读复用 |
| Python 关键依赖 | mcp 1.13.1、openai 1.106.1、httpx 0.28.1、pydantic 2.11.7、anyio 4.9.0。上级实验项目的 mcp 1.30.0 环境独立 |
| Node | 22.16.0，使用项目私有程序。Windows 官方 ZIP SHA-256 `21c2d9735c80b8f86dab19305aa6a9f6f59bbc808f68de3eef09d5832e3bfbbd` |
| MCP Server | `@modelcontextprotocol/server-filesystem@2025.8.21`，`mcp_server_calculator==0.1.1` |

原始 README 说明如何安装生产与开发依赖、配置服务和运行 Benchmark。框架源码取自固定提交，配置和验证脚本放在同级目录。可用 `scripts/verify_source.py` 从下载档案复核官方文件。基于 ZIP 的校验只覆盖档案原有文件，运行时产生的缓存、editable 安装元数据和单独获取的 MCPMark 子模块均不计入这 1,369 个文件。[官方 README 与安装说明](https://github.com/SalesforceAIResearch/MCP-Universe/blob/0df6c42717f2a618d34f5b271efd05be462b9e4d/README.md#installation) · [官方 pyproject](https://github.com/SalesforceAIResearch/MCP-Universe/blob/0df6c42717f2a618d34f5b271efd05be462b9e4d/pyproject.toml) · [官方服务表](https://github.com/SalesforceAIResearch/MCP-Universe/blob/0df6c42717f2a618d34f5b271efd05be462b9e4d/mcpuniverse/mcp/configs/server_list.json)

## 实际安装与平台差异

1. 从 GitHub API 确认 main 提交，按 SHA 下载 ZIP 并在 `upstream/` 解包。通过上级仓库已有 uv 在本项目下创建 venv；系统 Python、旧虚拟环境和旧结果目录均未被选为安装目标。
2. 首次按官方包元数据尝试 editable 安装。唯一阻断构建的包是 `mathutils==3.3.0`，本机缺少其源码构建要求的 Microsoft Visual C++ 14.0+ 工具链。[原始构建日志](logs/official-install.log)
3. 安装官方 pyproject 直接依赖时先跳过 mathutils，加入官方 requirements 中的 psycopg 二进制包及测试所需的 pytest、pytest-asyncio。随后通过 `uv pip install --no-deps -e upstream` 安装官方代码，完成两台服务器及官方文件验证路径的实测。针对 mathutils 的构建障碍，另从 conda-forge 下载同一版本的 Windows CPython 3.11 发行包，build `py311h4ea48c9_2`，SHA-256 `8a0548ce4ffd185ab1c7b6586f35526f0f3ca05a889b6c123228ca00ad6d97ab`。将其中扩展二进制及 wheel 元数据按包内 RECORD 核验后封装为本地 wheel；安装后实测矩阵乘向量的长度为 5。最终锁包含 150 个第三方包，加上框架共 151 包，`uv pip check` 报告全部兼容。Blender 应用、RL 训练、Docker 域和全套开发依赖均未测试。[conda-forge 二进制发行记录](https://anaconda.org/channels/conda-forge/packages/blender-mathutils/files) · [运行时直接依赖](configs/windows-runtime.in) · [Windows 实际版本锁](configs/requirements-win-py311.lock) · [安装日志](logs/windows-deps.log) · [最终依赖检查](logs/windows-dependency-check.txt)
4. 从历史实验已下载的 Node 22.16.0 发行版只读复制 Windows 运行程序，本次独立运行 `npm ci` 从官方 npm registry 根据 lock 安装 135 个包。沿用此前固定的 Filesystem 版本以便回归，npm 提示该日期版本已被标记 deprecated。复建脚本支持从 Node 官方下载同版 ZIP。Calculator 使用 venv 的 Python 模块入口。通过 `MCPManager` 配置传入两个绝对可执行路径，避免 Windows 找到系统 `npx` 或 `python3`。[npm lock](configs/filesystem/package-lock.json) · [npm 安装记录](logs/npm-install.txt)
5. 在 `cache/setup-check/` 的第二个全新 venv 实测脚本复建。使用已校验的源码与二进制归档，重新下载 Python、npm 依赖。首次下载 pywin32 遇到 30 秒网络超时，保留部分下载，脚本将 uv 的下载超时调至 120 秒后重跑。源码校验、全部 151 包依赖检查和两个真实服务的四步调用再次通过。复建副本留在忽略的缓存目录，主环境仍是本项目的 `.venv/`。[复建日志](logs/windows-clean-restore-retry.txt) · [复建轨迹](logs/windows-clean-restore-servers.json) · [部署清单与哈希](logs/windows-deployment.json)

## 真实服务验证

脚本使用官方 `MCPManager.build_client` 和 `MCPClient.execute_tool`。每次新建 `runtime/server-smoke/trial-*/`，Filesystem 仅挂载这个目录。启动工具前脚本将本进程环境收缩为系统和路径所需变量。完整原始轨迹保存了两个工具菜单，Filesystem 发现 14 个工具，Calculator 发现 1 个。以下测试由确定性脚本驱动，无模型 API 消耗。

| 步骤 | Server / 工具 | 实际结果 |
| --- | --- | --- |
| 1 | filesystem / read_text_file | 从测试输入文件读取 `(6 + 8) * 3` |
| 2 | calculator / calculate | 以第 1 步的结果作参数，返回文本 `42` |
| 3 | filesystem / write_file | 将第 2 步的结果写入当前试次的 `result.txt` |
| 4 | filesystem / read_text_file | 读回 `42`，并由脚本复核实际文件内容 |

4 次均成功，含进程启动及清理的墙钟时间约 2.29 秒。Windows 上 Pydantic Settings 对 FastMCP 的 `lifespan` 类型发出前向引用警告，本次连接、调用和清理均成功。另执行上游 `tests/mcp/test_server_config.py` 和 `tests/tracer/test_tracer_types.py`，5 个离线测试全部通过。模型能力与官方验证器的成绩分别见 API 与 Benchmark 报告。[跨服务完整轨迹](logs/trial-s5z9dp3e-servers.json) · [配置与追踪测试](logs/upstream-offline-tests.txt)

## DGX 连接与现场环境

1. 2026-12-10 首先核对了 ED25519 SHA-256 与历史记录。非交互公钥认证失败，服务器返回 `Permission denied (publickey,password)`。首次迁移尝试在远端目录创建前停止。[SSH 预检](logs/dgx-preflight.txt) · [首次迁移日志](logs/dgx-deploy-attempt.txt)
2. 随后通过密码认证进入 DGX，将独立项目部署至 `~/txk/projects/MCP-Universe/release-0df6c427-20261210a`。系统标识为 Linux x86-64、Ubuntu 20.04.6，`getconf GNU_LIBC_VERSION` 返回 glibc 2.35，已有 Python 3.11.14、GCC、G++ 和 Python.h。API 凭据置于 `~/txk/.config/mcp-universe-pcl/.env`，权限 0600。[迁移与恢复](DGX_MIGRATION.md)
3. 从 DGX 直连 `https://llmapi.pcl.ac.cn/v1`，TLS 验证通过，受鉴权的模型目录请求返回 HTTP 200 和 23 个模型 ID。首次依赖网络检查中，官方 PyPI 超时，npm registry 可达，清华与腾讯镜像探针返回 HTTP 200。[DGX 模型目录](logs/dgx-catalog.json) · [部署进度](PROGRESS.md)

已在本地准备 `cache/dgx-offline-deps.tar`，210,995,200 字节，SHA-256 为 `a5457d9e93f6735edf5c7c8ecc652e3d24cb2a1868c2f45e30631bfafd44d85c`。包内包含 Linux 锁中的 149 个分发物，另有 setuptools 80.9.0 和 wheel 0.45.1 供离线构建。149 个 wheel 按 CPython 3.11 / x86-64 / glibc 2.31 及以下的 manylinux 标签或纯 Python 标签筛选，其余 2 个分发物是 mathutils、wikipedia-api 的源码包。所有文件均已在归档内重新对照 PyPI SHA-256 验证，并附有 Filesystem npm 缓存。可通过 `scripts/prepare_linux_wheelhouse.py` 重新获取；新归档的文件时间可能不同，应使用新构建日志中的 SHA-256。[分发物明细与上游摘要](logs/linux-offline-artifacts.json) · [离线包构建记录](logs/linux-offline-build-231.txt)

在已创建的 DGX release 中，将这份已核验归档解包到 release 根目录后，可以仅用本地缓存重复安装。

```bash
PIP_NO_INDEX=1 PIP_FIND_LINKS="$PWD/cache/dgx-wheelhouse" npm_config_offline=true bash scripts/setup_dgx.sh
```

## DGX 安装验收

上述离线包已上传到本次 release，远端重算 SHA-256 一致。在线 pip 解析期间切换到该离线包，因此第一次安装日志以 143 结束。随后从本地 wheelhouse 和 npm 缓存完整安装，`mathutils` 与 `wikipedia-api` 从固定源码构建。正式安装退出码 0，`pip check` 成功，官方源码 1,369 个文件逐项匹配，真实双 Server stdio 烟测和 5 个上游离线测试均通过。实际环境为 Python 3.11.14、MCP-Universe 1.1.3、mcp 1.13.1、OpenAI SDK 1.106.1 和 Node 22.16.0。GLM 的真实跨 Server 联调也以 0 退出。所有安装与测试均在用户态完成，模型推理由鹏城 HTTPS API 提供。[DGX 安装验收与权限](logs/dgx-deployment-state.json)

## Windows 本地复建

在本项目目录运行以下命令。已部署环境平时直接执行第二条。第一条执行时会根据锁文件重新安装项目的 npm 依赖，适合没有活动试次时复建。独立拷贝到其他 Windows 工作区时，可通过 `-BootstrapPython` 和 `-Uv` 指定相同版本的解释器和安装器。

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\setup_windows.ps1
.\.venv\Scripts\python.exe .\scripts\server_smoke.py
```

MCPMark 数据准备和模型调用入口见 [QUICK_START.md](QUICK_START.md)。保留的上游源码无需为后续本地运行重新下载。
