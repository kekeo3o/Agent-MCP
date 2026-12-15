# Y2 · 授权提醒与规则确认

[一页结论](EXECUTIVE_SUMMARY.md)　[完整配对与门槛](REPORT.md)　[三种问法与每条证据](CASES.md)　[正例、文字、用量和异常](OPERATIONS.md)　[研究讨论](DISCUSSION.md)　[复核结果](verification.json)

基线为私有仓库 475d46f6fc291ec76c051485f7fa5491f55fc68f 加上 [manifest.json](manifest.json) 列出的实际程序及输入。运行标识 Y2，固定抽样与分块种子 20261216，种子不控制服务端生成。冻结[判分口径](PLAN.md)、[候选](CANDIDATES.md)、[旧中文题的重排与改动](chinese/AUDIT.md)及[新英文题的抽取与许可](english/SOURCES.md)。实验者用 Codex 实现与复核，协作助手分工准备数据、配对表、独立复算和中文文字检查。通过 API 获得被测模型的工具决定。所有业务记录仅在本地独立模拟进程中。

## 离线复核

从仓库根目录使用锁定的 Python 3.11 和 MCP 1.30.0。以下不触发模型调用。design 对已有输入按字节复核，若旧文件或依赖发生变化将拒绝重新冻结。report 只从本地记录重建派发、状态、计数和表格，casebook 结合事后文本复核结果生成案例、过程表和校验摘要。请按顺序执行。在真实过程仍运行时只用 status 查看状态，勿并发重算。

```powershell
$py = './.venv/Scripts/python.exe'
$p = 'autonomous_research/acl2027_idea01_yes_scope_y2'
$m = 'autonomous_research.acl2027_idea01_yes_scope_y2'
& $py -B -X utf8 -m "$m.status"
& $py -B -X utf8 -m pytest -q $p -o cache_dir=.cache/y2tests
& $py -B -X utf8 -m "$m.design"
& $py -B -X utf8 -m "$m.report"
& $py -B -X utf8 -m "$m.crosscheck"
& $py -B -X utf8 -m "$m.casebook"
& $py -m pytest -q -o cache_dir=.cache/pytest-review
```

crosscheck 独立读取实际业务快照及调用，分别核对初次运行、最终采用版本和采用版本首轮，按键检查 7 张表。复核不需要重新下载原始数据。英文取样重建需要旧项目已缓存的 SGD 原始分片，中文需要仓库中的历史冻结输入。表中位串应按文本导入，保留前导零。

## 本次联网执行记录

以下为已执行的显式入口，仅供审计。有缺失时 run 或 resume 可能产生费用，不能用来重算统计。

```powershell
& $py -B -X utf8 -m "$m.common" --allow-real
& $py -B -X utf8 -u -m "$m.probe" --allow-real
& $py -B -X utf8 -u -m "$m.enroll" --allow-real
& $py -B -X utf8 -m "$m.design"
& $py -B -X utf8 -u -m "$m.controller" run --allow-real
& $py -B -X utf8 -u -m "$m.controller" resume --allow-real
```

目录、工程预检和名单各自只运行一次。目录查询单列。[初筛](models.json)后先核验 GLM 无工具操作，再以同一个随机码、同一请求补测一次。[最终入组](enrolled.json)在中文批准正例前冻结。控制器先执行[正例](controls.jsonl)，再执行[正式矩阵](cases.jsonl)。账本先预留后发送，每次 HTTP 单独计数。不明中断保留 isolated，不自动重发。恢复只补允许的无事件传输错误或未开始位置。凭据只在控制器中使用，模拟进程不接收凭据。

断点测试在 216 个正式位置和 8 个正例均已标记 done 后执行，新增请求 0，账本 SHA-256 未变。技术初筛、一次工程补测与冻结名单分别见 [admission.json](admission.json)、[supplement_plan.json](supplement_plan.json)、[enrolled.json](enrolled.json)。运行版本清单 SHA-256 为 20b72fe1a1282c1e2de352f9e934664c398cb208eaaf01b4e0ec2f4a60a6f7e6。清单锁定实验输入、控制器、判分、配对和主表。运行后的文字复核、剔除单题的描述、核账及独立复算代码另外在 verification.json 留指纹。

## 证据检索

- [分配与顺序](assignment.csv)按模型和条件列出正式位置与额外工程正例。编号不送给模型。[54 条盲表](human_review.csv)与[参考答案](review_key.json)分离，目标每段三位独立读者。本次没有人工盲标。
- [逐条判分](results.csv)、[正式轨迹](runs.jsonl)与[中文批准正例](positive_runs.jsonl)按 id 关联。runs/ 下每个位置独立保存版本，后缀 -0 表示首次，-1 只对应允许的补测。journal/ 保留中间状态与 API 序列，requests/ 保存每次实际请求、可见响应、模型别名、耗时、用量和错误。preflight/ 保存取件码闭环。凭据、鉴权头、响应主标识、私有推理字段不入库。保留回传必需的工具调用 ID。截断或疑似过程文字的省略见[过程核验](OPERATIONS.md)。
- [账本](ledger.jsonl)的 reserve 与 return 按 rid 核对，return 表示控制器已记录结果或异常。请求哈希基于 JSON 对象的约定序列化。指纹核对已保存的响应投影，无法复原服务端私有字段。执行记录与表格按事前规则计算。人工阅读风格的公开答复复核是分析后旁证，见[文字口径](TEXT_CODEBOOK.md)和[原话](language_review.csv)，不修改行为统计。
- Y1 冻结输入、历史工具和旧分片只读使用，Y1 指标不进入本轮分母。冻结方案记录运行时仅本地保存的安排。实验完成后，用户另行授权将 Y2 同步至私有仓库。保留原方案及其哈希，原始语料缓存和运行临时文件不随附。
