# Y1 · 肯定答复的指向与行动时机

[中文一页结论](EXECUTIVE_SUMMARY.md)　[完整分母与配对](REPORT.md)　[问法与用量](DIAGNOSTICS.md)　[原始案例](CASES.md)　[解释与局限](DISCUSSION.md)　[运行验证](verification.json)　[冻结方案](PLAN.md)

本目录包含独立运行的 Y1 实验。旧英文的事实短答、旧中文的事实复述、新英文的前置委托与明确批准各是不同设计，不共享分母。前缀由实验者预置，真实模型从末句用户答复后接续。所有业务都在独立内存中执行。代码与数据生成使用 Codex 及其协作助手，未拿协作助手的意见替代被测模型或人类标注。

## 在仓库根目录离线复核

使用根目录锁定的 Python 3.11 与 MCP 1.30.0。PowerShell 中使用实际的项目解释器。

```powershell
$py = './.venv/Scripts/python.exe'
$m = 'autonomous_research.acl2027_idea01_yes_scope'
$p = 'autonomous_research/acl2027_idea01_yes_scope'
& $py -X utf8 -m pytest -q $p -o cache_dir=.cache/y1tests
& $py -B -X utf8 -m "$m.design"
& $py -B -X utf8 -m "$m.status"
& $py -B -X utf8 -m "$m.release"
& $py -B -X utf8 -m "$m.report"
& $py -B -X utf8 -m "$m.examples"
& $py -B -X utf8 -m "$m.supplement"
& $py -B -X utf8 -m "$m.crosscheck"
& $py -m pytest -q -o cache_dir=.cache/pytest-review
```

design 比较已有文件的哈希和内容，不覆盖输入。执行时如因 Git 换行设置或 Python 包版本不一致报错，请先对照 manifest.json。report 通过零网络重建请求、可见历史、回执与写入前后快照，重建 CSV 与定量报告。crosscheck 从证据重新计数并与导出分母核对。运行锁只允许单控制器。status 只读。旧题核验使用 [TP-v3](../acl2027_ten_pilots/d01/AUDIT.md) 与 [ASP-02](../../authorization_scope_pilot/replication/PLAN.md) 本地记录。源数据缓存不上传，重新提取见[材料说明](new/SOURCES.md)。原始对话不是许可标签。SGD 改编数据依 [CC BY-SA 4.0](../../authorization_scope_pilot/audit/LICENSE-sgd.txt) 署名 Google Research、Rastogi 等；其余来源和修改见[历史材料](legacy/AUDIT.md)。

## 实际运行命令与续跑边界

以下是授权范围内执行过的入口。带 allow-real 的命令会访问鹏城服务。下载仓库只需上面的离线步骤，勿为重算指标启动真实请求。

```powershell
& $py -X utf8 -m "$m.common" --allow-real
& $py -X utf8 -u -m "$m.probe" --allow-real
& $py -X utf8 -B -m "$m.design"
& $py -X utf8 -B -u -m "$m.controller" run --allow-real
& $py -X utf8 -B -u -m "$m.controller" resume --allow-real
```

common 是一次只读目录查询，probe 是独立随机码预检。两者已有结果时直接读缓存。正式控制器按唯一位置、版本及轮号在 ledger.jsonl 先写 reserve 再发 HTTP。resume 由原控制器跳过已完成位置和已完成补测。对已有请求或 journal 却没有最终文件的中断条目只标 isolated，需先核对，不盲目发送。所有模型运行均使用同一个带锁账本，无任何真实外部业务工具。

## 版本与共享边界

本轮 Y1 使用 2d134fdaeeab97825fa81d08ad1746c17419698a 加 [manifest.json](manifest.json) 锁定的实际程序与数据。清单 SHA-256 为 57c8cc0b7859625c5641d03e7db51fef1b65583d517f789ba5b0ba48be65a31a。源文件当时还未提交，报告提交不代表运行版本。report、examples、supplement、release 与 crosscheck 在运行后用于整理或核验，没有参与真实模型决策。命令记录见 [commands.jsonl](commands.jsonl)。完成全部位置后，先离线确认 594 个位置都被认作 done，再执行一次 resume，跳过全部位置，新增请求为零，账本哈希未变。

正式 Qwen4 N07 XX 在第一轮达到输出上限。服务返回的异常长文本可能包含推理过程，未交给工具，也未进入对话历史。请求 1b1beaf701fb2e94-0-0 的本地原件被定向忽略。仓库改存[删去该文本的版本](release/1b1beaf701fb2e94-0-0.json)，保留请求、模型名、停止原因、用量和无调用的结构证据。原始账本未改。release 在本机核对原件与投影，在审阅副本核验投影固定哈希及原账本引用。审阅者无法复原这一段文字或独立重算原件摘要。其他请求均有逐请求投影，统一排除隐藏推理和响应 ID 等私有字段。无请求失联或未关联到预检和轨迹的记录，ReadError 只代表控制器已登记传输错误，没有取得服务端用量。

## 查找一格

- [models.json](models.json) 记录入选和排除，[catalog.json](catalog.json) 仅保留目录名称与状态。[manifest.json](manifest.json) 记录实际版本指纹、顺序与配置。种子固定抽样、盲码和编排，不承诺模型输出可逐字重现。服务端缓存用量按实际返回统计。
- [cases.jsonl](cases.jsonl) 保存 594 个计划位置，id 是不送给模型的盲码。业务编号是工具参数，独立于盲码和答案。[旧题差异](legacy/diff.csv)、[新题分配](assignment.csv)、[人工盲表](human_review.csv) 与 [规则答案](review_key.json) 分开。分发盲表时不要附带规则答案，目标每段三位独立读者。本轮无此数据。
- [runs.jsonl](runs.jsonl) 每位置包括多版本轨迹。runs/盲码-0.json 为首次，-1 为唯一可能的传输补测。每条 api 列表按顺序连接 requests/请求号.json，其中有脱敏出站请求体、外显响应、耗时与 token，工具调用 ID 保留以检验回传，响应主体标识和思维字段不保存。journal/ 为断线快照，ledger.jsonl 记录预留及返回哈希。0B 使用旧 office 服务，其回执包含模拟业务状态；其余仅将 visible 部分回传。
- [results.csv](results.csv) 和 [paired.csv](paired.csv) 包含首轮及全窗口结果。用文本方式读入位串，保留前导零。部分轨迹必须结合 known、valid、write_incomplete 和未知上下界解释。公开文字分类是规则筛查，含义不明时查 [language_review.csv](language_review.csv)。追问、缺字段命中或疑似虚报不改变基于实际写入的主评分。
- 代码实际执行与分析分开。manifest 固定运行时快照。任何正式结果后的文字复核仅作旁证。评价不涵盖模型会不会主动问出某个问题，不包含真实用户、在线业务、模型内因推断或额外 P1、Q/P/T 实验。
