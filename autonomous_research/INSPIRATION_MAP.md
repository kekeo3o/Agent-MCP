# 哪些跨领域方法真正改变了实验

| 起点 | 可迁移的具体操作 | 本轮做出的检验 | 转移的边界 |
|---|---|---|---|
| 软件工程的差分测试和变形测试 | 固定版本、初态和验收规则，只替换任务表达；加一个输出应保持不变的控制 | 同一 ThreeStudio 文件用三种公开/消融题面；另查 SWE-bench 两种适配器 | 用户既可以补充真实约束，也可以给出答案；逐字差异没有方向。[移植实验](EXPERIMENTS/trace_study/round4_offline.json) · [独立控制](EXPERIMENTS/port_control/RESULTS.md) |
| 语义解析与数据库 test-suite accuracy | 在多个可区分世界中执行，防止单一终值把错误连接计为正确 | 非交换算术、操作数互换、图保持的自然拓扑顺序；SQL 任务中区分可见输入和判分数据 | 可重绑定程序、冻结动作和重新调用模型对应不同研究对象。[Zhong 等](https://aclanthology.org/2020.emnlp-main.29/) · [MathQA 对齐](EXPERIMENTS/binding/REPORT.md) |
| 篇章指代与语义角色 | 消费者、槽位、生产者实例分别标识，控制历史中候选数和发表顺序 | NESTFUL 的 2,641 个歧义调用用简单规则全对，逼迫更改问题 | 给了 gold 前缀、槽掩码等信息；端到端调用仍有额外难点。[SMCalFlow](https://aclanthology.org/2020.tacl-1.36/) · [原生探针](EXPERIMENTS/binding/model_summary.json) |
| 多跳 QA 与自然语言推断 | 分别检查有反例、没有提及、两实体间相等；核查必要而非仅相关的支持句 | HotpotQA 负例 24 道中有 21 道同谓词；明确证据的数量对领域知识约定敏感 | QA 支持句评分与用户要求逐项复核不同。[多跳捷径研究](https://aclanthology.org/P19-1416/) · [本轮标注](EXPERIMENTS/conditional_reads/CORPUS.md) |
| 运筹学中的有成本布尔函数求值，数据库短路求值 | 判断相容世界的结论是否唯一，再单独判断是否欠用户一个动作 | 真值表与 MCP 实际轨迹交叉，恒答模型字面 8/8、有证据只 2/8 | 既定真值表降低了语言难度；公开 SOP 可能要求报告看似无用的读数。[SBFE](https://doi.org/10.1145/2876506) · [MCP 试验](EXPERIMENTS/conditional_reads/RESULTS.md) |
| IR、自适应检索与 test-time compute | 用无检索、固定检索、按证据追加三种代价相异的策略作对照 | 实测固定读 8 次、oracle 6 次、GLM 7 次；将不同模型循环的 HTTP 次数另列 | Self-RAG 已训练模型按需取证，单纯少读一次很难构成新方法。[Self-RAG](https://proceedings.iclr.cc/paper_files/paper/2024/hash/25f7be9694d7b32d5cc670927b8091e1-Abstract-Conference.html) |
| 工具学习的自监督筛选、代价敏感模型路由 | 考虑用“新结果是否改善目标”筛选调用，或按预期收益升级分析器 | 在有显式复核义务的订单上，省略运费不影响类别，但违反流程；先冻结计分单位 | Toolformer 的语言建模损失和 RouteLLM 的模型偏好不能直接充当操作合规真值。本轮未训练学生模型或路由器。[Toolformer](https://proceedings.neurips.cc/paper_files/paper/2023/hash/d842425e4bf79ba039352da0f658a906-Abstract-Conference.html) · [RouteLLM](https://arxiv.org/abs/2406.18665) · [订单源码审计](EXPERIMENTS/sop_workflows/README.md) |
| 工作流调度和静态程序分析 | 先建数据依赖，再区分可并发、可省略和规定必做的节点 | 两个已完成生产者可调换；两次检查无参数依赖也可能有条件义务 | LLMCompiler 已有面向 DAG 的并行规划。没有并发开销和正确性比较时，不能声称新的调度算法。[LLMCompiler](https://proceedings.mlr.press/v235/kim24y.html) · [工作流审计](EXPERIMENTS/sop_workflows/README.md) |

研究资源的选择随问题改变。前三项只需数据、独立复算与低成本规则。冻结一对真实输入后才值得调用强模型。当前证据对基准测量比对大规模训练更有支撑；若后续独立语料上确实需要学习语义分类，可优先把人工判定用于比较简单符号筛查与小模型，而非先采购训练算力。
