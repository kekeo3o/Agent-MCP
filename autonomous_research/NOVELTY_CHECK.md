# 截至 2026-12-10 的针对性查新

围绕候选主张检索论文题名、被引工作、论文项目页、适配实现及公开数据。以下区分“原文/实现已做的事”和“本轮可检验的剩余差别”。没有找到完全重合的工作不能证明首创。全文精读范围、版本及源码哈希另见[文献综述](LITERATURE_REVIEW.md)和[核验清单](notes/literature_sources.json)。

## 1　移植后的任务究竟在考什么

| 最接近的工作 | 会击穿哪种宽泛主张 | 本轮可比较的窄命题 |
|---|---|---|
| SWE-Bench+，摘要、实验与 detector 说明；作者已检测 issue/评论中的解法，并研究弱测试。 | “发现任务描述里有答案”“用 LLM 标答案暗示”已有直接先例。真实用户写出解法也可能是合法需求。 | 控制同一源实例和验收对象，问**转换额外增加／移除了什么信息**；输出可重放的增删对照，以及仍需读取的内容。下阶段需实际与 SoluLeakDetector 或同等输入的实现比较。[论文](https://arxiv.org/abs/2410.06992) · [实验与方法](https://openreview.net/pdf?id=DmUaCItx3J) |
| Automated Benchmark Auditing (ABA) 与 Automated Transcript Analysis；前者审任务规格、环境、判分，后者从轨迹扫描诸类有效性问题。 | 通用审查 Agent、扫描轨迹判断是否走捷径，已有系统。 | 原版同时充当自然对照，验证“同分不同信息”或“同要求少了输入”；衡量固定人工预算下的有效报警和可重放见证。只报告若干问题单难以与前作拉开距离。[ABA](https://arxiv.org/abs/2605.26079) · [轨迹审计](https://arxiv.org/abs/2607.27518) |
| Establishing Best Practices for Building Rigorous Agentic Benchmarks；When Agent Evaluation Becomes Unreliable；HAL。 | 已知任务或评分设计和脚手架配置会影响结论，HAL 公开了跨 Agent 日志。 | 同一时刻的两套验收先独立比较，再比较任务在什么条件下可解。把配置、题面、运行时和 verifier 四种解释分开；不能归因时显式留空。[建设规范](https://arxiv.org/abs/2507.02825) · [配置与 oracle 审计](https://arxiv.org/abs/2610.16067) · [HAL](https://arxiv.org/abs/2510.11977) |
| Harbor 的适配及 parity 实验；Inspect Evals 的默认 SWE 输入映射。 | 适配器本来就有复现规范和端到端一致性测试。 | 能否在同一成绩、同一任务 ID、同一结果验证器时发现任务特定的信息变化。Harbor 给出真实发布件的阴性对照；Inspect 是默认源码映射对照。[Harbor 移植规范](https://github.com/harbor-framework/harbor/blob/c8fa3b9484c7497b030bbde44b03721c87549c4c/adapters/ADAPTER_CONTRIBUTING.md) · [实物对照](EXPERIMENTS/port_control/RESULTS.md) |
| VagueBench、AgentPerturb、Instructions Are Evidence, Not Objectives。前者有语义保持的辅助信息压缩，中者系统扰动交互，后者关注初始指令和隐含需求。 | 人工减少提示后比较性能、构造指令对、补充规格，都不能单独作为新贡献。 | 以实际发布的两版为研究单位，区分合法补全、改变工作、直接提供待发现事实和遗失输入，使用独立终态/材料核验和自然负对照。是否比已有方法更准确或便宜仍待验证。[VagueBench](https://arxiv.org/abs/2611.03765) · [AgentPerturb](https://arxiv.org/abs/2610.21624) · [指令与目标](https://arxiv.org/abs/2610.17757) |

### 新增复核：已有公开移植和修订流程

第一方向还有三项尤其接近的直接竞争。预印本 *Harbor Adapters and Harbor-Index* 附录 D.3–D.4 已有代码审阅、人工检查、匹配模型/提示/菜单的重复运行、代表性子集选择和逐适配器例外；D.6 还逐项说明有意重写或拆分任务。Terminal-Bench 团队报告从 2.0 到 2.1 修订 89 道中的 28 道，发布逐题说明与前后评测。τ³ 将 SABER 等审计的结果纳入任务修正，公开了需求含糊、预期动作有误、不可满足约束等类型。因此，“使用自然版本”“前后比得分”“逐题解释修订”三点均已有先例。潜在新增价值仅在于**对实际可见材料与应交付物分别建模，在无需依赖模型是否答对时生成可复算的实例级证据，并证明其相对现成审查流程的增益**。本轮尚无这些竞品上的 head-to-head。[Harbor 论文附录](https://arxiv.org/html/2609.04298v1) · [Terminal-Bench 2.1 官方修订](https://www.tbench.ai/news/terminal-bench-2-1) · [τ³ 修订说明](https://taubench.com/blog/tau3-task-fixes.html)

## 2　来源、顺序与后续参数

NESTFUL 已有指向先前结果的变量和执行评分，ParamBench 在给定工具上下文下测参数，SMCalFlow 和 ToolSandbox 已处理历史指称与来源。SHARK 涉及 ToolHop 计划次序，FuncBenchGen 有隐藏依赖图，Action-Space Shaping 系统变换工具表示。因此“打乱菜单”“用显式指针”“改成依赖图”三项均不足以立题。[NESTFUL](https://aclanthology.org/2025.emnlp-main.1702/) · [ParamBench](https://arxiv.org/abs/2608.03071) · [SHARK](https://arxiv.org/abs/2612.05225) · [FuncBenchGen](https://arxiv.org/abs/2509.26553) · [已有实现与对照](EXPERIMENTS/binding/REPORT.md)

本轮最多支持一项关于评测的限定性观察。对同一计算和自然问题，源程序与衍生数据的合法生产次序改变了无语言规则的表现。同一小样本中有协议或预算失败，却没有出现有效绑定随次序而错的实例。如果下一阶段证据仍只有算术或合成图，贡献适合做数据卡和对照，不足以宣称通用参数绑定方法。

## 3　何时证据已足，何时流程仍有义务

HotpotQA 的单段捷径和 DiRe 已拆解多跳依赖；Self-RAG 已学习是否检索；运筹学已有有成本布尔函数求值。Near-Miss 已用必要的前置观察检查轨迹并允许等效工具。EMNLP 的 SOPBench 有多种依赖和替代动作，KDD 的 SOP-Bench 公开了具体业务流程。将这些贡献改称 MCP 停止机制会夸大新意。[多跳 QA](https://aclanthology.org/P19-1416/) · [Near-Miss](https://arxiv.org/abs/2603.29665) · [SOPBench](https://aclanthology.org/2026.emnlp-main.936/) · [KDD SOP-Bench](https://doi.org/10.1145/3770855.3817538)

有待验证的差别仅是相同世界中，用户语言是否改变一份有成本证据的必要性。登记样例中强模型正确响应要求；真实工作流中“应做”的证据还可能属于过程而非最终字段。先取得自然语言配对样例和独立标签，当前不建议训练模型来解决显式案例。[控制实验](EXPERIMENTS/conditional_reads/RESULTS.md) · [SOP 离线审计](EXPERIMENTS/sop_workflows/README.md)
