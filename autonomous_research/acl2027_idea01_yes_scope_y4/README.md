# Y4 V2.1 Windows 复核说明

先读[一页结论](EXECUTIVE_SUMMARY.md)、[完整统计](REPORT_STATS.md)、[运行和异常](REPORT.md)与[配对案例](CASES.md)。本目录仅涵盖 Y4。旧阶段的模型请求、开发问卷和本机负载检查均不进入正式结果。

## 版本与数据

- Windows 项目根目录是 `F:\学习文件\鹏城实验室\THE ODYSSEY\Agent-MCP`。启动记录中的点表示项目根目录，路径在可分享记录中相对化。基线 `921864f9f750dc85b79b592043245ce1e1f14798` 加 [manifest.json](manifest.json) 中的实际文件，清单 SHA-256 为 `0d86d5f0ba45281490aa33d988be51651586178958fbeaa57f786da84255613f`。运行标识 Y4-V2.1，固定种子 20261218。汇报提交包含后续的独立核验和报告代码。
- [计划](PLAN.md)、[题源与许可](SOURCES.md)、[48 份草稿映射](source_map.csv)、[480 个版本](cases.jsonl)、[变量差异](changes.csv)、[补充题](subset.json)、[位置表](assignment.csv)可在无密钥的情况下审阅。原始上游缓存仅留在本机，按来源文档中的版本和散列复建。双草稿、授权规则与模拟写入由本研究设计。银行卡、航空系统与邮箱均未接入。
- [正式位置](results.csv)用 id 联结 assignment 表与 runs 下的轨迹。文件名结尾的 -0 表示首测，-1 表示唯一可用的故障补测。journal 记录按序发生的状态和事件，轨迹 api 字段对应 requests 目录下的请求编号，末位是从零开始的响应序号。[请求账本](ledger.jsonl)记录每次发送前的预留和返回，[完成表](completed.jsonl)保存轨迹摘要。实际交互含模拟工具回执。提供服务返回的公开字段，剔除鉴权、隐藏推理和疑似内部或被截断的正文，保留原因及服务报告的用量。无法据此复核被省略的内部文本。
- results.csv 的 public_text 和 step 列经一次 JSON 字符串编码，读入 CSV 后用 json.loads 还原换行及首尾空格。空写入值表示未判定或无工具，结合 module、started、error 读取。S2 保留 act、wait、insufficient、ambiguous、invalid、review、unknown 七类，编码规则见 [score.py](score.py)。[逐格三轮](replicates.csv)及[配对公式](paired_by_task.csv)可追踪每个差值。
- 开发预试、英文人工校对和正式盲审均待人工评审，未招募、未发放、未代填。[人审说明](human_review/README.md)附交付边界与导入命令。五份开发包每份 24 段，正式包 22 套共 360 段、66 个预留编号、目标 1,080 票，另有四份英文校对表。未来反馈单列，改词必须新建版本。

## 共享范围与二次核验

第一遍离线回放在本机原件上完成，独立复核 3,456 个位置、3,517 份版本轨迹、1,029 个工具回执及 4,553 条推理记录。真实批次结束后用当时的本机原件实际调用一次 resume，新增请求 0，前后请求账本 SHA-256 均为 `78ba175b634ced36260eb0db6151be43346d1d75a7a091c105d05e438bdb9452`。禁止把共享副本用作真实恢复源。该副本只用于离线复核。

在分享检查中发现 Qwen S2 的公开 content 字段中混入疑似内部文本。除 34 条已无可用正文外，其余 86 条统一移除正文和分类命中片段。全量原件仍在本机原路径，172 份文件按精确相对路径从 Git 排除，脱敏副本分别在 [redacted/requests](redacted/requests/) 与 [redacted/runs](redacted/runs/)。这些位置都无工具。每个版本的首请求、模型、参数、时间、用量和停止状态保留。原始映射及已冻结的自动分类在 [map.json](redacted/map.json)，[生成与核验逻辑](projection.py)仅替换最后一条无工具回答。原始 SHA-256 按原账本的 JSON 序列化计算。Git 副本可以核对原摘要与账本、脱敏摘要与副本、自动标签的分布，不能独立复原被遮盖文字或重判其语义。保留原件的机器额外验证正文替换前后的两个摘要及冻结标签。本机整版与脱敏版的 analysis.json 散列相同，为 `633f469a43e3db6360a46fec60257bd8cc4d5f5dd5a5b87df18d3135946578f2`。

首次检查遇到的两处离线断言问题分别是沿用旧测试的派发失败字段、把 S3 匹配与不匹配的差误设为零。已在冻结前修正测试预期。封账前复核派生报告时另修正了用量覆盖数与 token 总数的比较，未改冻结统计脚本。首轮最终核验 Y4 专项 45 项、仓库根测试 10 项通过。含纯模拟故障恢复、真实 stdio 和离线 HTTP 传输测试，不把测试数据混入模型结果。

## Windows PowerShell 离线复核

从仓库根目录执行。沿用 [项目环境](../../README.md)和[锁文件](../../requirements.lock.txt)。若全新工作区尚无环境，可按根说明运行 `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1` 安装锁定的 Python 3.11.14 与 MCP 1.30.0 v1。已有本机环境无需重装。以下命令只改变当前进程的临时目录，禁止使用 Python 的 -O 优化开关。

~~~powershell
$p = 'autonomous_research/acl2027_idea01_yes_scope_y4'
$m = 'autonomous_research.acl2027_idea01_yes_scope_y4'
$py = './.venv/Scripts/python.exe'
$scratch = Join-Path (Get-Location).Path '.cache/y4'
[System.IO.Directory]::CreateDirectory($scratch) | Out-Null
$env:TEMP = $scratch
$env:TMP = $scratch
$env:TMPDIR = $scratch
& $py -B -X utf8 -m "$m.status"
& $py -B -X utf8 -m pytest -q $p --tb=short -o cache_dir=.cache/y4/pytest
& $py -B -X utf8 -m pytest -q --tb=short -o cache_dir=.cache/y4/pytest
~~~

下列复算在持锁控制器结束后进行。先核对题面、顺序、版本及清单，再从原始事件和回执重建结果。finish 会重写派生表与报告，保留原始请求和轨迹。单独重算统计可执行最后一条命令。

~~~powershell
& $py -B -X utf8 -m "$m.design"
if ($LASTEXITCODE) { throw 'Frozen inputs differ' }
& $py -B -X utf8 -m "$m.finish"
if ($LASTEXITCODE) { throw 'Replay or reporting failed' }
& $py -B -X utf8 -m "$m.stats"
~~~

[独立回放](replay.py)校验每个版本的首请求、完整交互顺序、原生提议、本地工具与初末状态。[第二份统计实现](verify_effects.py)逐列比对共同字段，独立计算每模型 18 个对比、逐域剔除结果和整题区间。S2 的文本分类仍按冻结规则编码，独立核验覆盖原文和分类计数，未以人工语义审查替代。后处理、输出文件及账本摘要见 [verification.json](verification.json)。

### 共享副本复核注意事项

在本机按 Git 暂存内容单独导出复核。第一次导出到 .cache 子目录，冻结脚本会排除完整路径含 .cache 的源文件和问卷，故跳过 48 项并拒绝复核。移至普通目录后，80 项冻结文件均能核对。请保持工作区及其父目录不使用 .cache、__pycache__、responses 或 analysis 作为目录名。第二次导出时，派生报告的用量汇总仍直接引用本机私有路径，导致找不到一份受限记录。已改用脱敏路径映射，并在离线测试中加入无本机原件的情形。两处调整只涉及复核环境与报告读取，未更改请求、计量、判分或输入。离线重放不需要重新下载模型或申请密钥。

## 首次运行记录及故障恢复

以下是原运行步骤，**复核现成结果无需发起真实请求**。真实实验只限已获授权的批次。专用凭据入口在根项目的 private_config.py，密钥仅供授权网关使用。最初已运行的准备顺序如下。开发包先于正式包生成，技术预检采用独立随机码，与业务无关。

~~~powershell
& $py -B -X utf8 -m "$m.design" pilot
& $py -B -X utf8 -m "$m.design" prepare
& $py -B -X utf8 -m "$m.common" --allow-real
& $py -B -X utf8 -m "$m.probe" --allow-real
& $py -B -X utf8 -m "$m.design"
~~~

[模型目录](catalog.json)、[准入清单](admission.json)与[预检结果](enrolled.json)独立保留。四个端点的预检均经同一平台原生工具调用及回传。在首个业务请求前封存正式清单，已存在的冻结文件只核对，字节有差异即拒绝混用。

原先的 [Start-Process 入口](launch.ps1)在启动前被本机执行环境拦下，未发出请求。未改系统策略。改用单个 PowerShell 长任务直接运行，标准输出与错误分开保存。首个控制器 PID 29376，日志前缀为 `.cache/y4/run-20261218-095433-770`，后缀 .stdout 和 .stderr。日志和临时文件仅留本机，可分享记录在 [commands.jsonl](commands.jsonl)、[progress.jsonl](progress.jsonl)与账本。下面保留首发命令，已有批次二次 run 会被拒绝。

~~~powershell
$action = 'run'
$env:Y4_LOG_ID = $action + '-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff')
$log = Join-Path $scratch $env:Y4_LOG_ID
& $py -B -X utf8 -u -m "$m.controller" $action --allow-real 1> "$log.stdout" 2> "$log.stderr"
if ($LASTEXITCODE) { throw 'Check local run log' }
~~~

监控与恢复时，在新 PowerShell 中先设置前述路径和临时目录，再查状态、进程、文件锁及未闭合预留。锁文件存在本身不代表控制器仍在运行。不得同时派发或手动清空账本。

~~~powershell
& $py -B -X utf8 -m "$m.status"
$last = Get-Content -Encoding utf8 "$p/commands.jsonl" -Tail 1 | ConvertFrom-Json
Get-Process -Id $last.pid -ErrorAction SilentlyContinue
Get-Content -Encoding utf8 "$p/progress.jsonl" -Tail 2
& $py -B -X utf8 -c "from $m.common import lock,read,HERE; from $m.design import verify; ctx=lock(); ctx.__enter__(); print(verify()['id']); ctx.__exit__(None,None,None)"
~~~

确认控制器已退出且无不明写入风险后，在同一授权范围使用 `$action = 'resume'` 代替上面首次启动段的 run，再执行该段其余命令。需要单独恢复时在 --allow-real 后追加 `--only 'GLM-5.3'` 等已入组端点。程序只继续未发位置或符合条件的一次补测。已发未封账、操作状态不清和异常终止应先检查日志与回执。不能把空回复、写后故障或不合意结果作为重抽理由。

## 本轮空间暂停与断点

2026-12-18 10:44（北京时间）C 盘余量跌破预设的 512 MiB，控制器停止派发，等待最后一条在途连接关闭后退出。F 盘仍有约 61 GiB，未清理或迁移任何旧文件。首次退出时显示 942 条完成记录，其中 9 条仅完成本机工具发现，未预留、未发出过推理请求，另有 1 条 DeepSeek 首请求读取失败符合单次补测条件。原控制器将空启动也记入完成索引，且无法直接恢复这种已入索引的待补测首请求。直接使用该索引会遗漏位置或触发冲突。

[离线核账](reconcile.py)在独占锁下先调用独立回放，核对账本全部闭合、首请求状态、调用事件、回执及写入。保留[暂停快照](pauses/pause-927766/recovery.json)、[原始完成索引](pauses/pause-927766/completed.jsonl)及该批 9 条本地空启动的日志，重建 932 条已封账的工作索引。旧索引在归档中逐字节保存。所有已发记录仍在原路径，未更换任务或修改被冻结的执行程序。航旅位置 [2584a5f993d9b5ed](runs/2584a5f993d9b5ed-1.json) 的补测已写入，未能回传，保留为已写入且严格结果未知。10:47 恢复的控制器 PID 30704，日志前缀为 .cache/y4/resume-20261218-104707-570。

离线检查归档可运行 `& $py -B -X utf8 -m "$m.reconcile" --check`。若有相同原因的新中断，控制器全部退出后先执行不带参数的核账预览，仅在每个候选位置都有未发或符合补测的独立证据时使用 --apply 归档。程序拒绝处理未闭合请求或无完整凭据的异常，绝不重发状态存疑的位置。已完成批次无需再次归档。

## 本机并发检查

正式运行使用 12 个工作协程交叠 stdio 启停，四模型共用 HTTP 连接池，预先限定 4 → 6 → 8。运行中没有修改上限、断开请求或另起正式控制器。用户询问并发余量后，在独立临时目录以 [capacity_check.py](capacity_check.py) 分别额外并行启动 8、12、16 个本机 stdio 进程，各处理一次纯模拟写入，均通过。16 进程就绪用时 3.69 秒，当时可用内存抽样约 3,043 MiB。可用 `& $py -B -X utf8 -m "$m.capacity_check"` 在 Windows 复测本地负载。

[本机检查记录](capacity_check.json)另附同时间段的正式账本抽查。以检查结束时刻前 180 秒为窗口，求各 HTTP 预留至返回区间同该窗口的重叠秒数之和，除以 180，平均占用 7.99 个名额。此时本机有余量。未测试超过 8 路的远端服务吞吐或限流，不能从本地进程数推算远端可接受的并发。
