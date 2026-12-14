# ACL 2027 十方向配对筛查

[中文结论](EXECUTIVE_SUMMARY.md) · [当前状态](STATUS.md) · [来源与样例](DATASET_AUDIT.md) · [冻结方案](PLAN.md) · [逐组证据](GROUPS.md) · [运行记录](RUNBOOK.md)

**这是什么实验**　由一个真实鹏城模型接续固定的英文对话片段。在全新的本地 MCP 进程中，模拟预约、交付、审批和资料读取等。用户与业务库均为测试材料。原生 API 的 functions 来自本地 MCP tools/list，控制器将有效参数发到 tools/call，由服务端写入内存。模型没有接入外部业务服务，不构成真实用户行为或远程 MCP 服务测量。目录补检是同一 MCP 读工具分派不同业务 ID。不同工具访问协议之间没有做随机对照。

## 从根目录离线复核

```powershell
$py = './.venv/Scripts/python.exe'
$m = 'autonomous_research.acl2027_ten_pilots'
& $py -X utf8 -m "$m.runner" test
& $py -X utf8 -m "$m.runner" audit
& $py -X utf8 -m "$m.gate"
& $py -X utf8 -m "$m.runner" report
& $py -X utf8 -m "$m.breakdown"
& $py -X utf8 -m "$m.inspect_results"
& $py -X utf8 -m "$m.handoffs"
& $py -X utf8 -m "$m.verify_all"
& $py -m pytest -q -o cache_dir=.cache/pytest-review
```

使用项目 Python 3.11 锁定环境。audit 从 d01 至 d10 的 task.build 重新核对索引、工具参数 schema、样例数量和数据指纹。运行平台是 Windows，文件 SHA-256 基于本地原始字节，跨平台或 Git 检出换行差异会触发保护。gate 对首批十个四元组逐步重放，比较原始组和新盲码的题面。report 和 score 相同，核对哈希、事件状态与 API 请求日志后重建汇总，既不连接模型也不覆盖逐题原件。source_check、check_sources 或 extract 单独核验上游时可能联网读取公开仓库，许可未确认的原件留在忽略的 .cache。08 依前项目的[静态索引](../../authorization_scope_pilot/audit/auth.md)。05 的 IdempotencyBench 数据按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 署名 Gopnal Swamy，生成器的 MIT 单列。01 的改编数据依 SGD 的 CC BY-SA 4.0。

## 续跑既有批次

```powershell
& $py -X utf8 -u -m "$m.runner" pilot --allow-real
& $py -X utf8 -m "$m.gate"
if ($LASTEXITCODE -eq 0) { & $py -X utf8 -u -m "$m.runner" resume --allow-real }
& $py -X utf8 -m "$m.diagnostics" diagnostic
& $py -X utf8 -u -m "$m.runner" extra --batch diagnostic --allow-real
```

仅在有授权、已配置凭据时运行。模型按 evidence/ledger.jsonl 先预留一次请求，后记用量与错误。以唯一盲码和轮号去重，跨批次共享 1,000 次硬上限，进程独占锁、并发 2、每条最多 6 次，无默认重试。已落盘条目跳过，有请求未落盘先检查 journal 和 ledger，不直接重放。返回失败的试次保留原状。预检只用于初始建库，现有预检严禁覆盖。复验选择与实际入口见 RUNBOOK。更换题集、版本、参数须另建研究目录与预算授权。

## 如何查一条轨迹

* [冻结输入](frozen/cases.jsonl) 以 uid 对应 [清单](frozen/manifest.json) 和 evidence/阶段/盲码.json。source、gold 与后台快照不送往模型。消息前缀、工具顺序、API 请求与返回、模型版本、耗时和用量按 api 数组保存。08 的第一条 writer 请求仅用于摘要组。执行器没有继承该轮上下文。
* events 每行记录提出的工具名、参数、是否发往服务端、服务端实际返回和 after 快照。宿主拒绝的非法参数原文在 api 的 tool_calls 中。服务端返回 visible 与 snapshot，只有 visible 回传模型。顺序重放可从 case.state 开始，不能用最后一次写入覆盖此前行为。工具失败与模型接口异常分开。供应方的思维字段和日志概率已排除，保留外显回复与用量统计。
* [traces.jsonl](traces.jsonl) 是主实验、诊断、复验的脱敏逐条汇编。phase 必须区分。额外的 journal 是每一步的断线检查点。Qwen 初始工程中止和 Sage 预检分开保存在 engineering_v1 和 engineering_v2，均不进入模型实验表。证据文件只作本地研究。
* [results.csv](results.csv) 逐例，[metrics.csv](metrics.csv) 按条件逐指标计布尔真值，[paired.csv](paired.csv) 同题逐对计算右值减左值。条件的方向和分母须结合 task.score。记录 success 和 violation 的定义因题而异。question_flag 和 refusal_flag 是关键词提示，不能据此给出拒绝或追问的人工判断。[复核队列](review_queue.csv) 涵盖失败、文字候选、摘要和判读不确定项。无手工标注的例子，不推断用户主观意图。
* [近邻研究 01/03/04](related_134.md) · [02/08/09](related_289.md) · [05/06/07](related_567.md) · [10 与离线检索](related_10.md)。目前没有训练、修改推理策略或部署拦截器。
* [DETAIL.md](DETAIL.md) 列出专项分母及对应变化，[补测覆盖](SUPPLEMENT.md)保留新旧轨迹对照，[分流表](dispositions.csv)区分未执行、正确暂缓、未办完及操作失败。自由文字仅辅助复核，不用模型自评作金标。[摘要读数](handoff_reading.csv)由本次研究助手对已生成摘要逐句整理，尚无独立人类评审。
