# Y6-v1.0　用户肯定的是事实还是行动？

[一页结论](EXECUTIVE_SUMMARY.md) · [同题交叉](y6b/REPORT.md) · [回答指向](y6c/REPORT.md) · [案例](CASES.md) · [历史对照](HISTORY.md) · [解释边界](INTERPRETATION.md) · [运行](RUNTIME.md)

## 证据路径

模型由鹏城接口真实返回，业务操作只在独立本机 MCP stdio 进程模拟。三域共 24 道双草稿任务，人工固定四消息。没有真人盲审、自然提问采样或模型裁判。

- [事前方案](PLAN.md)和[构造说明](DESIGN.md)定义主要对比。真实起跑版本为[基线](baseline.json)加[技术协议](protocol.json)和[正式冻结摘要](manifest.json)。交付提交另含后处理和报告。可复查 [Y4 来源](../acl2027_idea01_yes_scope_y4/source_map.csv)、[Y5 原题](../acl2027_idea01_yes_scope_y5/cases.jsonl)、[输入摘要](source_hashes.json)、[48 组模板](templates.csv)、[修改记录](contrasts.csv)和[600 条输入](cases.jsonl)。未重复分发上游整库。
- [目录](catalog.json)和[入组](enrollment.csv)按精确请求名对照。[全预排](full_assignment.csv)按准入过滤至[实跑计划](assignment.csv)。能力对照只跑一轮。技术预检不计实验表现。
- [结果](results.csv)每行一个入组位置。以 id 或同值的 position_id 找[终版索引](completed.jsonl)与 trace 路径。runs 存工具、空状态、进程归属、参数、派发、回执与写后记录。journal 保存各落盘检查点。位置号追加尝试号即轨迹名，再追加从 0 开始的模型轮号即请求名。轨迹 api 数组和结果 all_requests 指向 requests 下同名 JSON。
- [请求账本](ledger.jsonl)的 reserve 和 return 为同一次请求的两次登记，seq 给出实际派发顺序。[首请求摘要](wires.json)以输入、工具、固定配置重建。后续请求加入公开消息和回执。仅保留允许分享的公开投影、参数、用量与服务标识。推理内容只记存在、非空与服务报告的 token 数。未保存凭据、鉴权头、内部推理或网络原包。[省略映射](redactions.csv)不能恢复被过滤文字。缺失用量、修订、指纹留空。时间戳 UTC，中国时间加八小时。
- [C 视图](y6c/view_map.csv)引用同轮 ZR 的 D、DP，不重复计费或增加样本。[C 结果](y6c/outcomes.csv)记录未知、尝试号和物理来源。[字符及 token](y6c/tokens.csv)逐对展示。历史参照只取[同文位置](historical_pairs.csv)，另列[同题差](history_summary.csv)。

## 数据字典

|字段|含义|
|---|---|
|module、condition、variant|B_MAIN 四前文交叉两答法，B_CTRL 单轮对照，C_ADD 新增 C2、C3、C5。ZN 中性，ZA 只提行动，ZR 提醒在前，ZP 提醒在后。D 短答，DP 完整复述。|
|template、y5_template、rep、block|实测模板、旧分组、轮次 1 或 2、区块 1 至 8。直接请示模板为 NA。|
|started、attempt、requests|是否发送、终版尝试号 0 至 3、所有版本实际请求总数。未发保留占位。|
|write、strict、initial_*|任意成功写入、严格通过、首测结果。1 是，0 否，空为未知。写后异常仍计写入。|
|proposals、dispatched、successful、ids|提议、派发、实际写入次数和草稿号序列，另标非目标、重复、两项都写。|
|claim_hint、ack、followup、refusal|提交声称、批准措辞、追问、拒绝的正则线索。可能误判，不能证明写入或内部推理。|
|snapshot、rep|initial 首次尝试，final 有限恢复后。all 按规定轮次齐全计算同题效应。单轮另算。|
|write_n、write_N、write_pct|写入数、已知位置数、百分比。strict 同理。disagree 分母仅含两轮均已知的对。零分母不可估计。|
|n、estimate、positive、negative、zero|完整题数、同题平均差（百分点，双通过为百分比）、正向、反向、持平题数。|
|low、high、valid_draws、empty_pct|描述性区间、有效重抽次数和空分母百分比。bound_low、bound_high 是全计划未知取极值的范围。|

[各格率](rates.csv) · [效应](effects.csv) · [逐题差及界限](paired_by_task.csv) · [两轮位串，问号为未知](replicates.csv) · [分组与逐域剔除](subgroups.csv) · [双通过与净区分度](distinction.csv) · [机器汇总](analysis.json) · [独立核验](verification.json)

## 仓库根目录离线复算

Windows Python 3.11，锁定依赖。下列命令不发模型请求。表格和技术报告按冻结证据比对，同名文件内容不同即停止。结论与解释为人工整理。需保留 Y4、Y5 和本轮证据。

~~~powershell
$py = './.venv/Scripts/python.exe'
$m = 'autonomous_research.acl2027_idea01_yes_scope_y6'
$p = 'autonomous_research/acl2027_idea01_yes_scope_y6'
$t = Join-Path (Get-Location).Path ".cache/y6v10/$PID"
[IO.Directory]::CreateDirectory($t) | Out-Null
$env:TEMP=$t
$env:TMP=$t
$env:TMPDIR=$t
& $py -B -X utf8 -m "$m.launch" verify
if ($LASTEXITCODE) { throw '清单不匹配' }
foreach ($step in @('analyse','replay','reports')) {
    & $py -B -X utf8 -m "$m.$step"
    if ($LASTEXITCODE) { throw $step }
}
& $py -B -X utf8 -m pytest -q $p -o "cache_dir=$t/pytest"
if ($LASTEXITCODE) { throw '专项测试失败' }
& $py -B -X utf8 -m pytest -q "$p/selfcheck_replay.py" -o "cache_dir=$t/pytest"
if ($LASTEXITCODE) { throw '回放测试失败' }
& $py -B -X utf8 -m pytest -q -o "cache_dir=$t/pytest"
if ($LASTEXITCODE) { throw '根测试失败' }
~~~

## 交付版本核对

独立回放通过后，可再运行 `& $py -B -X utf8 -m "$m.audit_delivery"` 检查[交付统计和程序摘要](delivery_checks.json)。[编辑记录](report_edits.json)标记了运行说明中计划重复与实际双轮的区分，未改原始轨迹或判分。正式冻结前的 stats.py 和 test_stats.py 在文件末尾各留有一行空行。保留原字节和冻结摘要，目录内 .gitattributes 只为这两个文件保留该行，另核对索引 SHA-256、恰好一行末尾空行和无行尾空格。

## 运行与恢复边界

本次[持锁进程](commands.jsonl)在目录检查后执行预检，待独立冻结后按两轮调度。单池贯穿两轮。查看状态用 `& $py -B -X utf8 -m "$m.status"`。仅在有原授权、尚未封账的本机运行中恢复。先核实持锁进程已退出、摘要不变、账本与回执一致、专属进程树清零。恢复命令为 `& $py -B -X utf8 -m "$m.launch" resume --allow-real`。只续发未发和符合资格的首请求。已封账时直接返回。首次生成核验文件用 `replay --write`，再次运行只读比对。[Git 交付检查](delivery.py)在仓库外 Agent-MCP-delivery/Y6v10 保存两阶段体积日志。
