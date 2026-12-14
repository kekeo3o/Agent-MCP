# 公开审计材料的复现

在仓库根目录的 PowerShell 中执行以下命令。脚本默认仅访问本地缓存，Python 标准库即可核对归档与依赖清单。

```powershell
$lit = "autonomous_research/information_fidelity/literature"
$py = "./.venv/Scripts/python.exe"
& $py "$lit/public_archives.py" sweplus
& $py "$lit/public_archives.py" benchguard
& $py "$lit/public_archives.py" locks
& $py -m unittest discover -s $lit -p test_public_archives.py -v
```

新工作区中若缺少公开 ZIP，可在前两条对应子命令后加 `--download`。已存在缓存会先核对 SHA-256。SWE+ 采用本目录中冻结的 Zenodo 原始记录 `zenodo_18005835_record.json`，避免在线记录的下载统计随时间改变。下载程序只接收与固定摘要一致的归档。

## SWE-bench+ 公开制品

冻结记录发布的文件名为 `SWE-bench-Plus-tests .zip`，扩展名前有空格。实验缓存名为 `cache/sweplus.zip`。共 197,046,213 字节，发布者 MD5 为 `4fc9382adac854b7c791244e52e2a0b6`，本地 SHA-256 为 `f40434bd41067a16edb97e073470eba02c922462a1cfaa7bad71102d584575cd`。记录和下载链接均可在结果中查到。[Zenodo 发布记录](https://doi.org/10.5281/zenodo.18005835)

归档含 45,490 个文件条目及 6,394 个目录条目。排除顶层 `logs/` 后有 95 个 Python 文件。8 个位于 `swebench/test_enhancer/`，包含路径选择、测试生成、模型调用与预测文件处理。另有 `swebench/harness/`、`swebench/inference/`、`swebench/collect/` 等目录。程序实际解析了这 8 个模块的顶层函数和类名，逐文件结果及摘要见 `sweplus_inventory.json`。

在日志以外的 136 个 Python、Markdown、TOML、YAML 和 shell 文件上，程序逐行匹配四组大小写无关的正则。涉及泄露的词命中 1 个文件，issue 或补丁字段命中 29 个文件，迁移词命中 1 个文件，测试生成或覆盖率命中 4 个文件。人工复核了两个孤立命中，`testgen.py:100` 描述清理生成结果的代码围栏，`harness/constants/c.py:175` 中 migration 出现在测试路径名中。当前检索范围内未识别出可直接输入原版与移植版任务包的信息保真分类器。生成日志、其他格式、跨行表述和其他发布版本均在检索范围之外。本次没有执行 SWE+ 的模型调用或生成测试。

## BenchGuard 固定源包

归档取自提交 `ffcbcc54166119daab558e29957f8a7a67031cfd`，SHA-256 为 `93c6c49972bcde007f2c4b49a9c7777f9cae461d4f862d530165d2bf1be5a377`。准备器复用 `cache/benchguard.zip` 和 `cache/benchguard-src`，读取、核对并按需还原官方 `src/benchguard/` 下 56 个文件。逐文件摘要见 `benchguard_inventory.json`。该范围满足本阶段协议组件的导入需要。完整发布项目、示例及 CLI 依赖可查固定提交。[BenchGuard 固定提交](https://github.com/XinmingTu/BenchGuard/tree/ffcbcc54166119daab558e29957f8a7a67031cfd)

展开前验证压缩包、成员名及目标路径，只允许指定子树的常规文件。发现缓存源文件已改动时会报错并保留现状。四个离线测试覆盖临时目录初次展开及重入、保留已有改动、错误归档摘要、拒绝非便携路径名。此步骤没有导入 BenchGuard 或发起模型请求。

## 两组本阶段专用依赖

两份锁根据实际使用的 Windows x86-64、CPython 3.11.14 依赖目录生成，分别含 BenchGuard 的 52 个包、IBM DefUse 的 3 个包。锁固定该目录内发行包的直接与传递依赖版本，`locks_inventory.json` 记录包数及锁文件 SHA-256。基础 Python 环境、其他平台和每个 wheel 的二进制摘要未纳入这两份锁。

在新工作区恢复到独立的目标目录。命令继续使用当前基础 Python，已解析的包均从锁清单中安装。本机还使用 `--offline` 将两份锁分别安装到全新临时目录，实际得到 52 和 3 个发行包。其他机器首次恢复需要包索引或对应 wheel 缓存。

```powershell
$lit = "autonomous_research/information_fidelity/literature"
$py = "./.venv/Scripts/python.exe"
uv pip install --python $py --target "$lit/cache/benchguard-deps" --no-deps -r "$lit/requirements-benchguard-win-py311.lock"
uv pip install --python $py --target "$lit/cache/ibm_defuse_deps" --no-deps -r "$lit/requirements-ibm-defuse-win-py311.lock"
& $py "$lit/public_archives.py" locks
```
