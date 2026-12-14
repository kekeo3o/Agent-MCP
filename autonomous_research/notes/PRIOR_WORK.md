# 本轮沿用哪些证据

| 既有阶段 | 核对到的材料与决定 |
|---|---|
| Phase I | Atlas 有 500 个原任务，411 个通过全菜单 schema 名称匹配。BM25、BGE、Hybrid 的下一步参考命中与实际办成任务之间有距离。可复用按任务分组和菜单构造，不能直接沿用其中的“错误”定义。[一期实验](../../mcp-routing-inertia/reports/EXPERIMENT_REPORT.md) |
| Phase II | 411 题的 1,616 个非首步样本，身份、参数、返回值的配对和多重比较是在同一题库上做的内部机制检验。本轮保留按任务而非逐槽独立采样的原则。[二期实验](../../mcp-routing-inertia/reports/phase2/EXPERIMENT_REPORT.md) |
| Phase III | 外部数据、小模型/路由器和真实 AllTools 执行暴露了不同瓶颈。150 次旧执行仅 7 次完成；参数、终止、内容和预算问题可同时存在。单个失败动作不能确定整条链失败的原因。[三期实验](../../mcp-routing-inertia/reports/phase3/EXPERIMENT_REPORT.md) · [API 执行](../../mcp-routing-inertia/reports/phase3/PCL_ALLTOOLS_REPORT.md) |
| Phase IV | Dynamic 跨工具子集强模型历史效应在不同语料可变号。新开发任务的 0/10 与旧开发回归的 1/10 不能支持可执行候选恢复。原有 20 题保留集继续封存，本文只有文件系统两端文本相等数量的机械汇总。[四期裁决](../../mcp-routing-inertia/reports/phase4/RESEARCH_FINDINGS.md) |
| 已部署环境 | 目录可见 23 项并不等于有 23 个可调用工具模型。DeepSeek-V4-Pro 和 GLM-5.3 均做过原生调用。GLM 已有真实跨 Server 正常终止记录，部署期同一批基准实际涉及四个任务 ID。本轮沿用隔离环境，没有使用 DGX GPU 训练模型。[早期测试](../../api_test/API_TEST_REPORT.md) · [接口复验](../../mcp-universe-lab/API_COMPATIBILITY.md) · [基准记录](../../mcp-universe-lab/BENCHMARK_REPORT.md) |

上轮目录的九份报告都纳入了前置盘点。下表记录与本轮决策最相关的内容，也便于避免把上轮设计当作本轮结果。

| 上轮文档 | 与本轮的关系 |
|---|---|
| [文献综述](../../research_exploration/LITERATURE_REVIEW.md) | 涵盖工具检索、执行、有状态任务和授权，49 条书目与正文核验数有区别。 |
| [论文分析](../../research_exploration/PAPER_ANALYSIS.md) | 复查其“动作是否应发生”和语义权限论文的测量单位；本轮把读证据和最终交付拆开。 |
| [候选池](../../research_exploration/IDEA_POOL.md) | 共 14 个候选，包含同源证据、对象错绑、集合指代等。 |
| [针对性查新](../../research_exploration/NOVELTY_CHECK.md) | 已有 Entity Binding、替代路径和完整性评测的直接先例；本轮只验证更窄的生成顺序与评分对象。 |
| [淘汰记录](../../research_exploration/REJECTED_IDEAS.md) | 三条路由主线继续关闭，额外的同名实体错误不能重启它们。 |
| [优先方向](../../research_exploration/TOP_IDEAS.md) | #02 部分办理、#14 澄清时披露、#13 动态集合分别需要不同的自然题源。 |
| [初验协议](../../research_exploration/PILOT_EXPERIMENTS.md) | 三项是具体协议而非真实模型成功率；本轮未将其计为新运行。 |
| [综合建议](../../research_exploration/RESEARCH_RECOMMENDATION.md) | 上轮建议先评估部分办理，本轮从工程基准和语料取证独立排序。 |
| [恢复入口](../../research_exploration/PROGRESS.md) | 区分已完成查新与待开跑试验；原目录保持原状。 |
