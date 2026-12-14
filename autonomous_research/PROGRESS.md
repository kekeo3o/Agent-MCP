# 本轮状态与恢复入口

**本轮研究交付已完成。建议先读[综合建议](RESEARCH_RECOMMENDATION.md)。** 当前投资顺序为基准移植中的输入与交付变化、工具链构造顺序的评测控制。模型行为、给定正确前缀的诊断、原始题面审阅和确定性反事实实验使用不同分母。

| 分支 | 可复查交付 |
|---|---|
| 前期材料与查新 | [四个阶段与上轮九份文档](notes/PRIOR_WORK.md) · [文献综述](LITERATURE_REVIEW.md) · [方法案例](RESEARCH_METHODOLOGY.md) · [直接竞争](NOVELTY_CHECK.md) |
| Idea 的演变 | [活动时间线](RESEARCH_LOG.md) · [六种路径与候选](IDEA_POOL.md) · [跨学科映射](INSPIRATION_MAP.md) · [淘汰依据](REJECTED_IDEAS.md) · [两个优先方向](TOP_IDEAS.md) |
| 文件系统与运行时 | [五轮报告和复跑命令](EXPERIMENTS/trace_study/REPORT.md) · [实例级数值筛查](EXPERIMENTS/port_triage/REPORT.md) · [修正后实际模型轨迹结果](EXPERIMENTS/trace_study/round5_live.json) |
| 自然跨域与独立控制 | [PostgreSQL、Notion](EXPERIMENTS/port_transfer/RESULTS.md) · [数据迁移最小反例](EXPERIMENTS/port_transfer/migration_witness.md) · [SWE-bench 真实发布件对照](EXPERIMENTS/port_control/RESULTS.md) · [ARC 的源数据、原生入口与 12 个发布 case](EXPERIMENTS/port_control/arc/results.json) |
| 中间结果来源 | [NESTFUL、MathQA、ToolHop 五轮实验与复算](EXPERIMENTS/binding/REPORT.md) · [全部八对模型输出的汇总](EXPERIMENTS/binding/model_summary.json) |
| 查证和停止 | [真实只读 MCP](EXPERIMENTS/conditional_reads/RESULTS.md) · [HotpotQA 分层标注](EXPERIMENTS/conditional_reads/CORPUS.md) · [两份公开 SOP](EXPERIMENTS/sop_workflows/README.md) |

## 用量与技术状态

本轮新模型请求全部为已授权的小样本 GLM-5.3，收到的模型标识为 glm-53。读取实验发送 19 次、收到 19 个响应；来源绑定发送 16 次、收到 15 个；两组 ThreeStudio 配对发送 25 次、收到 22 个。共 60 次请求，56 个有 HTTP 200 回包，合计可核验 67,912 输入和 18,444 输出 tokens。没有响应的调用其计费量未知；其中还有一次**有响应**但用满输出预算的绑定试次。公开模型轨迹重放、确定性策略与数据分析均不计入新推理数。

本轮在 Windows 已有隔离环境及新建的研究缓存完成；未占用 DGX GPU。项目原始代码基线和 Phase I–IV 研究结果保留。兼容的 Filesystem Node 依赖锁放在本轮实验子目录，可独立恢复。原工程测试实际运行 10/10 通过，pytest 提示旧缓存目录不可写，不影响断言结果。研究原始素材、运行配置、失败轨迹及对照均分支保存；文献综述明确区分全文、摘要和源码核验。

## 从现有记录恢复

在 Agent-MCP 根目录的 PowerShell 执行。第一条只读现有记录，检查核心分母、报告相对路径和 API 用量。其余命令仅重新汇总已保存数据。

```powershell
.\.venv\Scripts\python.exe autonomous_research/EXPERIMENTS/verify_outputs.py
.\.venv\Scripts\python.exe autonomous_research/EXPERIMENTS/conditional_reads/analyze.py
.\mcp-routing-inertia\.venv\Scripts\python.exe autonomous_research/EXPERIMENTS/binding/summarize_probe.py
.\mcp-universe-lab\.venv\Scripts\python.exe autonomous_research/EXPERIMENTS/port_transfer/migration_witness.py
```

## 尚未建立的证据

独立宿主上具有相同含义的自然阳性证据、两位真人的盲标、与现成审计器的独立比较、以及框架间模型能力或排名变化仍未建立。若下一轮只能解决一项，先选第二宿主的盲标与反例复验。已给出的一到两周计划包含何时停止、发表测量结果或进入方法开发的条件。[下一轮投入条件](RESEARCH_RECOMMENDATION.md)
