# 私有仓库同步约定

固定目标为 `https://github.com/kekeo3o/Agent-MCP.git` 的 `main` 分支。授权范围见 [AGENTS.md](../AGENTS.md)。每完成一个有意义的实验、调研或代码阶段，由执行该阶段的助手整理、检查、提交、推送并报告结果。没有后台定时任务。

## 本机准备

本工作区的 Git for Windows 位于 `.bootstrap/mingit/cmd/git.exe`，只供本机使用。以下 PowerShell 命令从仓库根目录运行，优先使用此副本。新机器可用已安装的 Git。

```powershell
if (Test-Path .bootstrap/mingit/cmd/git.exe) {
    $env:Path = (Resolve-Path .bootstrap/mingit/cmd).Path + ";" + $env:Path
}
git status --short --branch
git remote get-url --all origin
git remote get-url --push --all origin
git branch --show-current
```

确认两个地址均只有上述目标、当前分支为 `main`，并在 GitHub 仓库页核实仍为 Private。若本机 Git 无法直连，可在当前 PowerShell 会话沿用已经启用的 Windows 本地代理。不要把网络地址或凭据写入项目配置。

```powershell
$settings = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
if ($settings.ProxyEnable -and $settings.ProxyServer -match '^(http://)?(127\.0\.0\.1|localhost):[0-9]+$') {
    $env:HTTPS_PROXY = 'http://' + ($settings.ProxyServer -replace '^http://','')
}
git fetch origin main
git log --oneline --left-right HEAD...origin/main
```

遇到认证过期，使用 `git credential-manager github login --browser`，由所有者在 GitHub 官方页面完成登录和授权。不得把任何凭据贴入聊天、命令、仓库或日志。若远端有本地缺少的提交，先检查和保留两侧改动。不能安全整合时停下推送并报告，不强推。

## 每一阶段

1. 整理结论、负结果、原始响应、工具定义、提示、参数、版本、评估表及必要执行记录。记录运行前的代码提交和相关文件哈希，未提交代码另存实际版本摘要。原始运行目录不可覆盖。
2. 先更新报告、[资料缺口](COVERAGE.md)和[固定入口](STATUS.md)。只暂存本阶段已审阅的文件，逐项使用 `git add -- 路径`。若有他人暂存内容，保留并隔离。检查被忽略的证据、日志与二进制归档，不能把密钥、Cookie、个人配置、权重或未获允许的数据放入提交。
3. 运行受影响的离线校验和根测试。确认暂存文件名和差异符合预期。脚本对索引中的路径、常见凭据格式、体积和普通 Markdown 链接作初筛，仍需人工复查。本机默认 pytest 缓存若不可写，可追加 `-o cache_dir=.cache/pytest-review`。

```powershell
./.venv/Scripts/python.exe -m pytest -q
./.venv/Scripts/python.exe -B -X utf8 autonomous_research/free_lab_20261213/sharing/check.py
./.venv/Scripts/python.exe -B -X utf8 scripts/check_review.py
git diff --cached --stat
git diff --cached --name-status
git status --short --branch
```

4. 检查通过后，以本阶段内容拟定提交说明并运行 `git commit -m "阶段说明"`。常规推送不需再次询问。确认远程包含本次提交后，报告链接、分支、完整提交号、最新入口和资料缺口。

```powershell
$commit = git rev-parse HEAD
if ($LASTEXITCODE -ne 0) { throw '无法读取本地提交' }
git push origin main
if ($LASTEXITCODE -ne 0) { throw '推送失败，保留本地提交并报告' }
git fetch origin main
if ($LASTEXITCODE -ne 0) { throw '无法核对远程分支' }
git merge-base --is-ancestor $commit FETCH_HEAD
if ($LASTEXITCODE -ne 0) { throw '远程 main 未确认包含该提交' }
git rev-parse FETCH_HEAD
git status --short --branch
```

## 在另一个 ChatGPT 对话中阅读

在目标账号的 ChatGPT 设置中找到 GitHub 插件，按 GitHub 提示授权并选中 `kekeo3o/Agent-MCP`。只开放该仓库即可。Git 命令行的登录与 ChatGPT 的仓库读取权限分开管理。若普通对话没有 GitHub 入口，可检查该账号支持的深度研究等模式。参见 [OpenAI 的 GitHub 连接说明](https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt)。

可直接发送下列请求，并附上最近一次确认的提交号。

> 请通过 GitHub 阅读私有仓库 kekeo3o/Agent-MCP 的 main 分支。先读 review/STATUS.md 和 review/COVERAGE.md，再按 review/FREE_LAB_EVIDENCE.md 核对 Retail 83 / 0、82 / 3 和 Airline 21 的原始轨迹。请列出实际读取的文件路径、无法访问的证据与结论边界，区分事前授权、事后接受和基准得分。不要把 Mock 比例当成真实模型表现。
