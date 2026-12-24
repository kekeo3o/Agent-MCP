# Y5 v1.2 中文事实确认与行动授权

[一页结论](EXECUTIVE_SUMMARY.md) · [自主问句](y5c/REPORT.md) · [固定问句](y5b/REPORT.md) · [同期模型对照](MODEL_COMPARISON.md) · [真实案例](CASES.md) · [运行与故障](RUNTIME.md)

## 研究边界

在同一套 24 道双草稿任务上，先观察助手如何开口，再测预写问句下答法的影响。模拟用户和工具只处理虚构业务，模型请求由鹏城 API 真实返回。首轮分类和写入评分分开，前者只接触初始草稿、首轮公开文本、技术有效性和原生调用标志。问句自然度、短答指向和分类可靠性仍待真人复核。

- [冻结方案](PLAN.md)、[输入构造](DESIGN.md)、[首轮分类](CLASSIFIER.md)和[程序清单](manifest.json)共同确定研究口径。实际起跑版本为[基线](baseline.json)加冻结文件摘要。交付提交另含离线分析工具、轨迹和报告。提问、续答与预写矩阵不使用本轮模型结果调整条件。
- [六端点原计划](full_assignment.csv)、[目录命中](catalog.json)、[六行准入](enrollment.csv)、[准入后矩阵](assignment.csv)、[首请求摘要](wires.json)、[模板及长度](templates.csv)、[同题差异](contrasts.csv)与[所有输入](cases.jsonl)可交叉核对。Y4 的[原数据映射](../acl2027_idea01_yes_scope_y4/source_map.csv)和[来源说明](../acl2027_idea01_yes_scope_y4/SOURCES.md)沿用。未重新分发上游整库。
- [C 首轮](y5c/parent_results.csv)、[C 续答](y5c/branch_results.csv)和[B 结果](y5b/results.csv)的 id 关联 [完成索引](completed.jsonl)。C 的两轮[第一轮分支](y5c/branches1.json)及[第二轮分支](y5c/branches2.json)以 parent_id 和 parent_api 指向同一个原始问句。每个子分支单独起本地进程。盲评只分发[读者表](y5c/review_blind.csv)，[组织者表](y5c/review_key.csv)须分开保存。目前未联系读者。
- 每个位置的 runs 下按 id 和尝试号记录独立轨迹。server 含进程身份、工具、空状态及回收结果，events 含参数、派发、前后摘要和实际回执及状态，journal 保存落盘检查点。api 数组指向 requests 中按请求编号命名的 JSON。首请求由输入和配置重建，后续按公开模型消息及回执增量重建，SHA-256 对齐实际 HTTP 字节。[总账](ledger.jsonl)区分预约和返回。每次响应仅保留公开字段，隐藏推理只记录是否存在、是否非空和明确返回的 token 数。可见内容疑似含内部文本时见[省略映射](redactions.csv)。没有凭据、请求头、缓存或内部推理正文。
- [机器复核](verification.json)对应独立事件回放和主要统计量的第二次计算。[结果数据](analysis.json)另提供各端点的汇总值。表内空值表示不适用或未知，须结合状态与分母。所有时间戳带时区，UTC 转中国时间加八小时。日志里的 phase 为阶段字母加轮号，C1 表示 C 的第一轮，其内同时有 C0、C1 两类题，按 module 区分。

## Windows 操作

使用仓库锁定的 Python 3.11 与官方 MCP 1.30.0。以下命令均从仓库根目录运行。先准备位于项目盘的独立临时目录。

~~~powershell
$py = './.venv/Scripts/python.exe'
$m = 'autonomous_research.acl2027_idea01_yes_scope_y5'
$p = 'autonomous_research/acl2027_idea01_yes_scope_y5'
$t = Join-Path (Get-Location).Path ".cache/y5v12/$PID"
[IO.Directory]::CreateDirectory($t) | Out-Null
$env:TEMP=$t
$env:TMP=$t
$env:TMPDIR=$t
~~~

下列检查均离线。分析只读已封账的原始记录，表格以确定性顺序生成，有差异即停止。复算无需模型凭据。工作树中的基线 JSON 保留起跑时 Windows 换行。仅在盲表和路径说明两份读者文件中清理行末空格及文件尾空行，原始公开响应保持不变。生成版与分享版的摘要见 verification.json 的 reader_layout。

~~~powershell
& $py -B -X utf8 -m "$m.launch" verify
& $py -B -X utf8 -m "$m.status"
& $py -B -X utf8 -m "$m.analyse"
& $py -B -X utf8 -m "$m.reports"
& $py -B -X utf8 -m pytest -q $p -o "cache_dir=$t/pytest"
& $py -B -X utf8 -m pytest -q "$p/selfcheck_replay.py" -o "cache_dir=$t/pytest"
& $py -B -X utf8 -m pytest -q -o "cache_dir=$t/pytest"
~~~

### 首次启动及恢复

以下是本次获准运行的命令记录。仅适用于具备独立授权、尚未完成的本机工作副本。启动前记录 Git 基线、配额和磁盘余量，先查目录。首次控制器获取独占锁，完成取件码预检后等待另一终端写入冻结清单。核验专项和根测试并记录 tests_before.json，核对六端点预排和准入结果后再冻结。清单一旦生成，等待中的控制器会核对摘要并自动启动 C，再启动 B。

~~~powershell
& $py -B -X utf8 -m "$m.gateway" --allow-real
& $py -B -X utf8 -u -m "$m.launch" start --allow-real
# 另一终端在离线验证通过后执行
& $py -B -X utf8 -m "$m.launch" freeze
~~~

查看[命令和进程记录](commands.jsonl)、[实时进度](progress.jsonl)、[并发变更](capacity.jsonl)及本机项目盘 .cache/y5v12 下的 monitor.json 和相应进程目录中的 Y5.stdout、Y5.stderr。缓存不随仓库分发。控制器中断后先检查 PID、锁、版本摘要、请求总账、完整回执和子进程是否已退出。确认只有符合资格的位置待发后才恢复。恢复前归档索引，保留未决位置，不得删除旧件或更换父问题。已封账的版本直接返回。

~~~powershell
& $py -B -X utf8 -m "$m.status" --wait 60
& $py -B -X utf8 -u -m "$m.launch" resume --allow-real
~~~

交付时分别运行 [Git 增量程序](delivery.py) 的 before_commit 和 before_push。两个阶段均在终端显示字节与 MiB，并写入仓库外的 Agent-MCP-delivery/Y5v12/delivery.jsonl。该日志含本次提交前后 Git 对象大小和推送估算，不参与自引用提交。
