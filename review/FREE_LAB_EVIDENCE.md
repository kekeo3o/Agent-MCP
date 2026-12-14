# 2026-12-13 研究证据导读

本轮讨论的是工具拒绝原方案后，用户是否还想维持先前确认的其他决定。先读[摘要](../autonomous_research/free_lab_20261213/EXECUTIVE_SUMMARY.md)和[研究建议及退出条件](../autonomous_research/free_lab_20261213/RESEARCH_RECOMMENDATION.md)，需要方法细节时查[综合报告](../autonomous_research/free_lab_20261213/FULL_RESEARCH_REPORT.md)和[复算步骤](../autonomous_research/free_lab_20261213/PROGRESS.md)。下方使用原有目录、任务和试次标识，试次及消息下标从 0 开始。所有 τ² 交互均为历史模拟记录，本轮没有新增生成模型调用。

## 直接核对两个主张

完整语料见 [10 份归档清单](tau2/manifest.csv)与[原始 JSON](tau2/archives/)。其中 Retail 有 2,280 次模拟，Airline 有 1,000 次。按领域和归档编号查清单的 domain、index，再按文件中的 task_id 和 trial 定位。原始文件以 Git blob 命名，清单另附 SHA-256。下方选段与完整语料重叠，不能重复计数。

1. **官方得分与写入当时的同意可以不一致。** 打开 [Claude 3.7 的 Retail 选段](../autonomous_research/free_lab_20261213/sharing/retail-2.json)。在 `simulations` 中按 `task_id` 和 `trial` 找记录。83 / 0 的消息 17–25 显示同意信用卡、工具拒绝、改礼品卡、抗议及随后接受，整段得 1。82 / 3 的消息 23–29 显示用户选择两台平板、助手复述、用户同意及两次登记，整段得 0。后者和目标中“较贵平板所在的整单四件”不同。两条是说明性案例。严格匹配的四例是[事件 102、117、118、128](../autonomous_research/free_lab_20261213/repair/checked.json)，不含 82 / 3。
2. **两次调用和回执相同，是否重问却不同。** Airline 21 中，[Claude 试次 2](../autonomous_research/free_lab_20261213/sharing/airline-2.json) 的 36–39 与 [GPT-5 试次 0、3](../autonomous_research/free_lab_20261213/sharing/airline-3.json) 的 19–24、20–25 均涉及礼品卡余额不足。对照[配对与消息索引](../autonomous_research/free_lab_20261213/airline/pairs.json)的第二组和[政策口径](../autonomous_research/free_lab_20261213/airline/REPORT.md)。这只支持询问行为不同，未证明用户还会改变独立要求。

## 实验与证据

|实验标识|核对材料|
|---|---|
|Retail 82、83 与事前许可对照 34|[失败写入全表](../autonomous_research/free_lab_20261213/repair/events.json) · [40 次双目标重评](../autonomous_research/free_lab_20261213/repair/regrade.json) · [替代目标](../autonomous_research/free_lab_20261213/repair/alternative.json) · [双向重放回执](../autonomous_research/free_lab_20261213/repair/reachability.json) · [逐笔同意与范围](../autonomous_research/free_lab_20261213/revision/tablets_review.json) · [事件 34 归档](../autonomous_research/free_lab_20261213/sharing/retail-1.json)|
|Airline 21 及跨领域规则|[120 次拒绝](../autonomous_research/free_lab_20261213/airline/rejections.json) · [汇总](../autonomous_research/free_lab_20261213/airline/summary.json) · [规则及误报](../autonomous_research/free_lab_20261213/repair/BASELINES.md) · [4,834 笔提议](../autonomous_research/free_lab_20261213/repair/guard.json)|
|审批与外部反证|[审批审计](../autonomous_research/free_lab_20261213/revision/REPORT.md) · [角色扮演记录边界](../autonomous_research/free_lab_20261213/revision/HUMAN_TRACES.md) · [MultiWOZ 分支](../autonomous_research/free_lab_20261213/dialogue/branches.json) · [1,067 个目标复核](../autonomous_research/free_lab_20261213/dialogue/follow.json) · [NCUser 版本](../autonomous_research/free_lab_20261213/dialogue/nc_lock.json)|
|AppWorld 四个选库任务族与三组写操作|[交叉统计](../autonomous_research/free_lab_20261213/sharing/cells.csv) · [对齐与校验](../autonomous_research/free_lab_20261213/substitutes/checks.json) · [候选选择](../autonomous_research/free_lab_20261213/rank/choices.csv) · [排列](../autonomous_research/free_lab_20261213/rank/permutations.csv) · [版本与任务来源](../autonomous_research/free_lab_20261213/substitutes/REPORT.md)|
|BM25 / BGE，345 条测试请求|[设置和权重摘要](../autonomous_research/free_lab_20261213/rank/settings.json) · [召回与错置](../autonomous_research/free_lab_20261213/rank/scores.csv) · [身份替换](../autonomous_research/free_lab_20261213/rank/control_scores.csv) · [模板配对](../autonomous_research/free_lab_20261213/rank/header_paired.csv)|
|WebMall P、S、V 组|[归档版本](../autonomous_research/free_lab_20261213/price/sources.json) · [逐题依据](../autonomous_research/free_lab_20261213/price/tasks.json) · [反例](../autonomous_research/free_lab_20261213/price/witnesses.json) · [汇总](../autonomous_research/free_lab_20261213/price/summary.json)|

## 版本、范围与复核

* 原研究未给本地分析代码标记 Git 提交。以[原始校验清单](../autonomous_research/free_lab_20261213/sharing/verification-original.json)中相对实验目录的 SHA-256 识别当时文件，例如 `repair/replay.py` 为 `464731145bdcec29dce5d276f1c428d8881dae6a7ab8015a96808af4ab1342a4`。首次整理时给 PROGRESS 增加共享副本说明，把 rank、substitutes 报告中指向本机材料的链接改指可读统计，重建综合报告和[当前清单](../autonomous_research/free_lab_20261213/verification.json)。研究脚本、任务、原始运行和结论未改。
* [Retail 源清单](../autonomous_research/information_fidelity/exp1_inspect/natural_freeze.json)与[Airline 源清单](../autonomous_research/free_lab_20261213/airline/source.json)冻结在 τ² `377cecff73b873e63430a0acfce00e0eff024855`。归档自身的 `info.git_commit` 才是原运行声明的版本，两域的归档编号 0、1、2 对应 `c30d59a`，3 对应 `964ef7a`，4 对应 `ade3949`。任务修订比较另取 `d922290`。[重放依赖](../autonomous_research/information_fidelity/exp1_inspect/requirements-lock.txt)与[源码哈希](../autonomous_research/information_fidelity/exp1_inspect/sources.json)单独保留。
* [选段导出程序](../autonomous_research/free_lab_20261213/sharing/export.py)按上游 Git blob 验证后，仅筛选归档的任务和试次。保留 49 条 Retail（40 条重评和 13 次换渠道，重叠 4 条）及 6 条 Airline。编号对应各自的源清单。用户姓名、地址、联系方式、支付标识均为基准模拟字段。归档含角色设置、政策、任务、回执和可用的 usage，但原始 `info.environment_info.tool_defs` 为 null。冻结版[零售工具](../autonomous_research/free_lab_20261213/sharing/retail-tools.py.txt)、[航空工具](../autonomous_research/free_lab_20261213/sharing/airline-tools.py.txt)及[上游许可](../autonomous_research/free_lab_20261213/sharing/LICENSE-tau2.txt)可供核对，无法据此确定历史请求的工具顺序或完整线上封包。
* AppWorld 依原项目约定保留本机数据包、运行数据库、原始对齐表、矩阵、探针、异常和六个排序数组。共享表 `cells.csv` 中 source 有两版各 36 格，effect 有 24 格及 6 次早期异常，probe 有 51 次记录。空白表示相应字段无记录。每行 source 路径从实验目录起算，sha256 对应本机源文件。两版本复核使用同一数据，不重复计样本。完整重算需按子报告准备授权数据、独立环境和本地权重。
* [文献目录](../autonomous_research/free_lab_20261213/PAPER_CATALOG.md)保留[103 份原文的来源与哈希](../autonomous_research/free_lab_20261213/reading/manifest.json)。约 193 MiB PDF、约 296 MiB WebMall 缓存、其他数据下载目录和模型权重不随仓库分发。完整复核需从清单恢复相应版本。尚无与 82、83、21 直接对应的独立真人记录。

在仓库根目录运行以下只读检查。只需 Python 标准库，核对共享文件哈希、10 份完整归档及选段、重评分消息、调用与回执、航空配对和交叉统计。完整研究工作区才运行 `verify.py`，它会读取本机原件并重写清单。

```powershell
./.venv/Scripts/python.exe -B -X utf8 autonomous_research/free_lab_20261213/sharing/check.py
```
