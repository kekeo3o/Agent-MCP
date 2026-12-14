# 调研论文索引

五组检索共留下 109 条索引记录。按完整标题归并重叠条目后共 104 篇，其中 28 篇有逐篇正文深读。按下表年份，87 篇来自 2025 或 2026 年。同文的分支编号并列保留，工作坊、Industry Track、Findings、主会和仅有公开稿的工作在发表栏区分。此表按问题定向选样，不能用各类条目数估计领域发文量。

年份沿用各检索记录。D 组记录 arXiv 首发年，正式出版可在下一年度。每行列代表作者；完整署名以所链接原文为准。阅读层次为“深读”的论文有专节，其余标示该条实际核读层次。检索记录中用于解释工具协议的文档、工程讨论与数据材料不计为论文。[机器可读目录](evidence/corpus.json) · [正文深读](PAPER_DEEP_DIVES.md)

## 工具发现、参数与规划

| 编号 | 论文与代表作者 | 年份与发表状态 | 阅读层次 | 纳入理由与原文 |
|---|---|---|---|---|
| T01 | ComplexMCP: Evaluation of LLM Agents in Dynamic, Interdependent, and Large-Scale Tool Sandbox · Yuanyang Li 等 | 2026 · ICML 2026，PMLR 正式论文 | 正文深读 | 在 7 个有状态与 8 个无状态服务中，按初态、目标和终态计分，同时度量遗漏和额外修改。 [原文](https://proceedings.mlr.press/v306/li26ij.html) |
| T02 | Beyond Single-Shot: Multi-step Tool Retrieval via Query Planning · Wei Fang 等 | 2026 · Findings of ACL 2026，正式论文 | 正文深读 | 先分解需求，再根据检索器实际反馈改写查询，比较域内格式训练、域外迁移及后续执行收益。 [原文](https://aclanthology.org/2026.findings-acl.2090/) |
| T03 | Completeness and Cost of Retrieval Structures for Multi-Tool Requests in LLM Agents · Shuyang Zhang | 2026 · arXiv 预印本，尚未核实正式发表 | 正文深读 | 用工具全集包含率与真实执行对照，说明单工具排名和多工具指标可改变系统排序。 [原文](https://arxiv.org/abs/2610.41905) |
| T04 | Do Agents Need to Plan Step-by-Step? Rethinking Planning Horizon in Data-Centric Tool Calling · Naoki Otani 等 | 2026 · ACM CAIS 2026，正式论文 | 正文深读 | 在同一执行环境比较逐步反馈和失败时重规划，按调用图、检索容错性及重复调用剖析差异。 [原文](https://arxiv.org/abs/2605.08477) · [发表记录](https://doi.org/10.1145/3786335.3813129) |
| T05 | Explore Separately, Adopt Selectively: Execution-Guided Tool Use over Large Tool Libraries · Anna Mazhar 等 | 2026 · arXiv 预印本，尚未核实正式发表 | 正文深读 | BRIA 将候选工具分到独立上下文执行，再选择采纳证据，报告全留分支的消融及读写边界。 [原文](https://arxiv.org/abs/2610.22688) |
| T06 | Speculative Actions: A Lossless Framework for Faster Agentic Systems · Naimeng Ye 等 | 2026 · ICLR 2026，正式论文 | 正文深读 | 慢模型仍决定提交动作，以较便宜模型猜测和预启动候选以降低延迟，给出资源和语义前提。 [原文](https://arxiv.org/abs/2510.04371) · [发表记录](https://openreview.net/pdf?id=P0GOk5wslg) |
| T07 | ToolGraph as a Q-Function for Test-Time Scaling of Tool-Use Agents · Ke Shen 等 | 2026 · NeurIPS 2026 PTA Workshop 接收论文 | 正文深读 | 对照同图上的 PageRank、动态规划、图模型与读具体状态的语言模型估值，揭示纯类型可达性的局限。 [原文](https://arxiv.org/abs/2611.20569) · [发表记录](https://ptaworkshop.github.io/accepted-papers.html) |
| T08 | Retrieval Models Aren’t Tool-Savvy: Benchmarking Tool Retrieval for Large Language Models · Zhengliang Shi 等 | 2025 · Findings of ACL 2025，正式论文 | 原始摘要、书目与发表信息筛查 | ToolRet 汇集约 7,600 个检索任务、约 43,000 个工具，检验传统 IR 检索器向工具说明的迁移。 [原文](https://aclanthology.org/2025.findings-acl.1258/) |
| T09 | ToolHop: A Query-Driven Benchmark for Evaluating Large Language Models in Multi-Hop Tool Use · Junjie Ye (叶俊杰) 等 | 2025 · ACL 2025 长文，正式论文 | 原始摘要、书目与发表信息筛查 | ToolHop 从问题出发构造 995 个查询和 3,912 个关联工具，使中间依赖与最终答案可检验。 [原文](https://aclanthology.org/2025.acl-long.150/) |
| T10 / E11 | ToolSandbox: A Stateful, Conversational, Interactive Evaluation Benchmark for LLM Tool Use Capabilities · Jiarui Lu 等 | 2025 · Findings of NAACL 2025，正式论文 | 原始摘要、书目与发表信息筛查 | 按里程碑匹配动态轨迹，支持用户模拟和隐含状态依赖，降低必须照抄唯一轨迹的限制。 [原文](https://aclanthology.org/2025.findings-naacl.65/) |
| T11 | DynamicMCPBench: A Trace-Grounded, Effect-Scored Benchmark for LLM Agents over Live MCP Servers · Jerzy Kamiński 等 | 2026 · EMNLP 2026 Industry Track，正式论文 | 原始摘要、书目与发表信息筛查 | 从成功轨迹提取路径无关的效果检查点，在 121 个服务、750 题上要求独立三次均通过。 [原文](https://aclanthology.org/2026.emnlp-industry.202/) |
| T12 | Plan or Retrieve First? A Scale Study of Tool Discovery Architectures · Mingfei Zhang 等 | 2026 · EMNLP 2026 Industry Track，正式论文 | 原始摘要、书目与发表信息筛查 | 比较先生成抽象函数签名再找实例和直接匹配，ToolBench 单工具与复杂组合任务上的优劣发生交叉。 [原文](https://aclanthology.org/2026.emnlp-industry.19/) |
| T13 | Dependency-Complete Tool Discovery for Enterprise AI Agents · Genliang Zhu 等 | 2026 · arXiv 预印本，尚未核实正式发表 | 原始摘要、书目与发表信息筛查 | 同时要求暴露先决项与完成证据，比较旧索引增量复用及全量重新发现，逻辑索引成本下降未必使规划输入缩短。 [原文](https://arxiv.org/abs/2612.01375) |
| T14 | MCP-Atlas: A Large-Scale Benchmark for Tool-Use Competency with Real MCP Servers · Chaithanya Bandi 等 | 2026 · NeurIPS 2026 海报，会议官网有记录 | 原始摘要、书目与发表信息筛查 | 在 36 个服务器的 1,000 个任务上以细粒度声明评分，为只读多源工具探索提供外部参照。 [原文](https://arxiv.org/abs/2602.00933) · [发表记录](https://neurips.cc/virtual/2026/poster/139650) |
| T15 | Robust Function Calling for LLM Agents Under Interface Drift · Aniruddha Chattopadhyay 等 | 2026 · NGEN-AI 2026 接收，会议日程已列出，正文为审前稿 | 原始摘要、书目与发表信息筛查 | 在接口语义固定的实验中拆分候选集与参数描述变化，评估单次受限修复与直接重试。 [原文](https://arxiv.org/abs/2610.23342) · [发表记录](https://ngen-ai.org/program.php) |
| T16 | HyperAgent: Planning and Acting over Tool-Schema Hypergraphs for Tool-Use LLM Agents · Zian Zhai 等 | 2026 · arXiv 预印本，尚未核实正式发表 | 原始摘要、书目与发表信息筛查 | 将工具作为输入至输出 schema 的超边，按当前缺失条件扩展生产者，在 AppWorld 检查计划执行。 [原文](https://arxiv.org/abs/2608.02650) |
| T17 | ToolForge: A Data Synthesis Pipeline for Multi-Hop, Multi-Turn, and Self-Reflective Tool-Use Data · Hao Chen 等 | 2026 · EMNLP 2026 主会，正式论文 | 原始摘要、书目与发表信息筛查 | 从 19 种基础虚拟工具及生成变体合成多跳、多轮、自我纠错轨迹，以较低调用成本训练工具模型。 [原文](https://aclanthology.org/2026.emnlp-main.1250/) |
| T18 | CCTU: A Benchmark for Tool Use under Complex Constraints · Junjie Ye (叶俊杰) 等 | 2026 · Findings of AACL 2026，正式论文 | 原始摘要、书目与发表信息筛查 | 以 4 类 12 种约束构造 200 个案例，逐步执行验证规则，区分约束和任务完成。 [原文](https://aclanthology.org/2026.findings-aacl.85/) |
| T19 | Toolformer: Language Models Can Teach Themselves to Use Tools · Timo Schick 等 | 2023 · NeurIPS 2023，正式论文 | 原始摘要、书目与发表信息筛查 | 通过语言模型预测损失筛选有帮助的调用样本，为何时调用、传参及整合返回提供早期对照。 [原文](https://proceedings.neurips.cc/paper_files/paper/2023/hash/d842425e4bf79ba039352da0f658a906-Abstract-Conference.html) |
| T20 | ToolLLM: Facilitating Large Language Models to Master 16000+ Real-world APIs · Yujia Qin 等 | 2024 · ICLR 2024，正式论文 | 原始摘要、书目与发表信息筛查 | 以大规模真实 API 描述、指令和搜索轨迹训练工具模型，为后续稳定环境及检索评估提供历史起点。 [原文](https://arxiv.org/abs/2307.16789) · [发表记录](https://proceedings.iclr.cc/paper_files/paper/2024/hash/28e50ee5b72e90b50e7196fde8ea260e-Abstract-Conference.html) |
| T21 | AppWorld: A Controllable World of Apps and People for Benchmarking Interactive Coding Agents · Harsh Trivedi 等 | 2024 · ACL 2024 长文，正式论文 | 原始摘要、书目与发表信息筛查 | 9 类应用、457 个 API 和 750 道任务的仿真系统支持程序化终态评分，可检验跨工具操作。 [原文](https://aclanthology.org/2024.acl-long.850/) |
| T22 | Rethinking Stateful Tool Use in Multi-Turn Dialogues: Benchmarks and Challenges · Hongru Wang 等 | 2025 · Findings of ACL 2025，正式论文 | 原始摘要、书目与发表信息筛查 | DialogTool 与 VirtualMobile 将工具创建、执行、角色一致回复纳入完整交互周期的分阶段评价。 [原文](https://aclanthology.org/2025.findings-acl.284/) |
| T23 | SING: Synthetic Intention Graph for Scalable Active Tool Discovery in LLM Agents · Qiao Xiao 等 | 2026 · arXiv 预印本，尚未核实正式发表 | 原始摘要、书目与发表信息筛查 | 从意图、工具和协作模式构图，按不断变化的子目标主动检索，在多个基准和含 7,471 个工具的目录上比较。 [原文](https://arxiv.org/abs/2606.16591) |

## 交互、澄清、记忆与协作

| 编号 | 论文与代表作者 | 年份与发表状态 | 阅读层次 | 纳入理由与原文 |
|---|---|---|---|---|
| I01 | Value of Information: A Framework for Human–Agent Communication · Yijiang River Dong 等 | 2026 · ACL 2026 主会长文 | 正文深读 | 用对终端动作的期望效用增量减去提问成本选择问题并决定何时停止，在三个可模拟答复的环境比较固定轮数和置信阈值。 [原文](https://aclanthology.org/2026.acl-long.1987/) |
| I02 | Structured Uncertainty guided Clarification for LLM Agents · Manan Suri 等 | 2026 · Findings of ACL 2026 | 正文深读 | SAGE 显式表示工具与参数层面的不确定性，构建独立多样化的澄清任务，比较推理时策略及训练。 [原文](https://aclanthology.org/2026.findings-acl.2028/) |
| I03 | Ask Early, Ask Late, Ask Right: When Does Clarification Timing Matter for Long-Horizon Agents? · Anmol Gulati 等 | 2026 · NeurIPS 2026 官方海报名录 | 正文深读 | 在三个环境强制改变一次澄清发生的进度，比较信息类型、模型、无信息和先验完整条件。 [原文](https://arxiv.org/abs/2605.07937) · [发表记录](https://neurips.cc/Downloads/2026) |
| I04 | Why Bother Me Again? Benchmarking Personal Agent Memory for Interaction Preferences · Jialin Li 等 | 2026 · arXiv 预印本 | 正文深读 | MemPABench 跨会话考察提问、通知等偏好，区分写入、检索、情境适用和执行。 [原文](https://arxiv.org/abs/2610.30485) |
| I05 / E22 | DynaRev: Benchmarking Web Agents under Dynamic Goal Revision · Shiqi Zhang 等 | 2026 · arXiv 预印本 | 正文深读 | DynaRev 在完成里程碑时引入追加或替换目标，区分即时适应、最终约束与成本，并检查上下文干预。 [原文](https://arxiv.org/abs/2610.40133) |
| I06 | CollabLLM: From Passive Responders to Active Collaborators · Shirley Wu 等 | 2025 · ICML 2025，PMLR | 正文深读 | 用模拟多轮的长期回报训练协作策略，在编程、写作、数学以及一项真人写作研究中评估。 [原文](https://proceedings.mlr.press/v267/wu25i.html) |
| I07 | Ask, Answer, or Act: Learning Interaction Modes for Tool-Use Agents · Tianyu Fu 等 | 2026 · EMNLP 2026 主会 | 原站摘要与书目信息核对 | 将工具智能体的交互模式决策显式化，区分主动询问、直接响应与执行。 [原文](https://aclanthology.org/2026.emnlp-main.1335/) |
| I08 | Why Act Without Asking? Evaluating Mobile GUI Agents under Ambiguous Instructions · Yeongjae Cho 等 | 2026 · EMNLP 2026 主会 | 原站摘要与书目信息核对 | MID-Bench 将产生用户提问作为移动界面操作中的可选项，测试有歧义的任务中是否实际提问。 [原文](https://aclanthology.org/2026.emnlp-main.1236/) |
| I09 | Towards Preference Following in Tool Calling Language Agents · Zhi-Yuan Chen 等 | 2026 · Findings of ACL 2026 | 原站摘要与书目信息核对 | APOLLO 评测代理从用户对话历史推断偏好并落实到函数调用的能力。 [原文](https://aclanthology.org/2026.findings-acl.1676/) |
| I10 | Clarify When Necessary: Resolving Ambiguity Through Interaction with LMs · Michael JQ Zhang 等 | 2025 · Findings of NAACL 2025 | 原站摘要与书目信息核对 | 通过与模拟用户的互动判断何时应澄清，比较匹配题意的回答和无谓的交互。 [原文](https://aclanthology.org/2025.findings-naacl.306/) |
| I11 | Learning to Ask: When LLM Agents Meet Unclear Instruction · Wenxuan Wang 等 | 2025 · EMNLP 2025 主会 | 原站摘要与书目信息核对 | Noisy ToolBench 改写清晰任务，Ask-when-Needed 允许代理向用户索取缺失信息，用 ToolEvaluator 检验。 [原文](https://aclanthology.org/2025.emnlp-main.1104/) |
| I12 | When and What to Ask: AskBench and Rubric-Guided RLVR for LLM Clarification · Jiale Zhao 等 | 2026 · Findings of ACL 2026 | 原站摘要与书目信息核对 | AskBench 联合评估提问时机、问题内容，并用 rubric 指导可验奖励训练。 [原文](https://aclanthology.org/2026.findings-acl.845/) |
| I13 | Learning Personalized Agents from Human Feedback · Kaiqu Liang 等 | 2026 · arXiv 预印本 | 原站摘要与书目信息核对 | PAHF 在行动前检索及主动获取偏好，行动后用反馈更新记录，覆盖静态和变化的偏好。 [原文](https://arxiv.org/abs/2602.16173) |
| I14 | When Users Change Their Mind: Evaluating Interruptible Agents in Long-Horizon Web Navigation · Henry Peng Zou 等 | 2026 · arXiv 预印本 | 原站摘要与书目信息核对 | 将任务中的增补或替换指令插入网页导航过程，比较单次与多次中断后的行为。 [原文](https://arxiv.org/abs/2604.00892) |
| I15 | Ask Now, Use Later: Benchmarking the Proactivity Gap in Long-Lived LLM Agents · Bin Wu 等 | 2026 · EMNLP 2026 主会 | 原站摘要与书目信息核对 | 将提前发现未来信息需求、向用户询问及后续实际利用放入同一长程评测。 [原文](https://aclanthology.org/2026.emnlp-main.1505/) |
| I16 / D29 | MuddleBench: Benchmarking LLM Agents Across Surface Ambiguity and Information Completeness · Beiduo Chen 等 | 2026 · arXiv 预印本 | 原站摘要与书目信息核对 | MuddleBench 通过匹配版本分开表面指称含糊与信息充分程度，检验作答、澄清与不可判定。 [原文](https://arxiv.org/abs/2612.05041) |
| I17 | Morae: Proactively Pausing UI Agents for User Choices · Yi-Hao Peng 等 | 2025 · ACM UIST 2025 | 正文深读 | Morae 让 UI 代理预判操作中的用户选择，面向盲人和低视力用户测量应停的地方与交互体验。 [原文](https://arxiv.org/abs/2508.21456) · [发表记录](https://doi.org/10.1145/3746059.3747797) |
| I18 | ProductAgent: Benchmarking Conversational Product Search Agent with Asking Clarification Questions · Jingheng Ye 等 | 2025 · EMNLP 2025 Industry Track | 原站摘要与书目信息核对 | 在可交互的商品搜索中通过提问缩小不确定性，评价会话推荐与获取需求的关系。 [原文](https://aclanthology.org/2025.emnlp-industry.25/) |
| I19 | LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory · Di Wu 等 | 2025 · ICLR 2025 | 原站摘要与书目信息核对 | LongMemEval 通过长历史对话测试信息提取、跨会话推理、时间推理、知识更新及应拒答情形。 [原文](https://proceedings.iclr.cc/paper_files/paper/2025/hash/d813d324dbf0598bbdc9c8e79740ed01-Abstract-Conference.html) |
| I20 | WebLINX: Real-World Website Navigation with Multi-Turn Dialogue · Xing Han Lu 等 | 2024 · ICML 2024，PMLR | 原站摘要与书目信息核对 | WebLINX 发布人类协作网页导航的对话、页面状态与动作示范，可抽样查找自然修正及所指页面。 [原文](https://proceedings.mlr.press/v235/lu24e.html) |
| I21 | When Users Change Their Minds: Measuring and Repairing Intent Drift in LLM Agents · Yanjie Zhang 等 | 2026 · arXiv 预印本 | 原站摘要与书目信息核对 | IntentFlux 将多轮修订分解为活动目标和失效依赖，检验以前的要求是否仍干扰最终回答或工具动作。 [原文](https://arxiv.org/abs/2609.32520) |
| I22 | Clarify the User or Verify the World? Uncertainty Routing for Proactive Agents · Zhaofeng Li 等 | 2026 · arXiv 预印本 | 原站摘要与书目信息核对 | ProUR 将依赖用户的意图与可从环境验证的世界状态分开，选择行动、向用户提问或调用证据。 [原文](https://arxiv.org/abs/2609.32255) |
| I23 | When Should AI Agents Ask? Clarification Requests Under Limited Human Attention · Hanzhao Wang 等 | 2026 · arXiv 预印本 | 原站摘要与书目信息核对 | 多个代理共享有限人类答询能力，比较提问对本地任务和排队系统整体效用的影响。 [原文](https://arxiv.org/abs/2610.41129) |

## 执行、恢复、过程评价与验证

| 编号 | 论文与代表作者 | 年份与发表状态 | 阅读层次 | 纳入理由与原文 |
|---|---|---|---|---|
| E01 | UndoBench: Separating Task Competence from Recovery Capability in Tool-Using AI Agents · Dolly Sah 等 | 2026 · 预印本，arXiv v1 | 正文深读 | 在同一工作流分别跑正常与故障条件，仅在原本能完成的试次上算条件恢复率，同时用真实效果历史查重。 [原文](https://arxiv.org/abs/2610.05622v1) |
| E02 | REVISE: Validity-Guided Recovery for Online Revisions in Agent Workflows · Ruoling Qi 等 | 2026 · 预印本，arXiv v2 | 正文深读 | 用读取集合、控制依赖和版本日志证明可复用性，证据不完整时退化到重算后缀或全部重启。 [原文](https://arxiv.org/abs/2609.00643v2) |
| E03 | InterventionBench: Can LLM Agents Adapt to Mid-task User Interventions? · Jaehoon Lee 等 | 2026 · 正式，Findings of EMNLP 2026 | 正文深读 | 在 AppWorld/WebArena 比较一开始执行新要求与中途接到同一新要求，单列替换、添加、删除和取消。 [原文](https://aclanthology.org/2026.findings-emnlp.698/) |
| E04 | Measuring Session State Recovery for Crashed LLM Agents · Sahil Suneja 等 | 2026 · 预印本，arXiv v1 | 正文深读 | 在可重复的本地推理条件下交叉操控恢复会话历史与保留外部世界，分离丢失的规格信息和已经外化的工作。 [原文](https://arxiv.org/abs/2612.00477v1) |
| E05 | AgentProcessBench: Diagnosing Step-Level Process Quality in Tool-Using Agents · Shengda Fan 等 | 2026 · 正式，ACM SIGKDD 2026，第 2 卷 | 正文深读 | 标注正确有效、中性探索、错误有害三种动作，比较逐步准确率、首错定位与独立标注消融。 [原文](https://arxiv.org/abs/2603.14465v2) · [发表记录](https://doi.org/10.1145/3770855.3817494) |
| E06 | Talk, Evaluate, Diagnose: User-aware Agent Evaluation with Automated Error Analysis · Penny Chong 等 | 2026 · 正式，ICLR 2026 | 正文深读 | 按子目标给进度、每轮进度和进度曲线面积，区分同一终点下的不同对话过程。 [原文](https://arxiv.org/abs/2603.15483v1) · [发表记录](https://openreview.net/pdf?id=fHsVNklKOc) |
| E07 | Lineage-driven Fault Injection · Peter Alvaro 等 | 2015 · 正式，ACM SIGMOD 2015 | 正文深读 | 从成功执行的数据出处导出可破坏所有已知证明的候选干预，再通过重跑找到反例或在给定模型内排除。 [原文](https://people.ucsc.edu/~palvaro/molly.pdf) · [发表记录](https://doi.org/10.1145/2723372.2723711) |
| E08 | Sagas · Hector Garcia-Molina、Kenneth Salem | 1987 · 正式，ACM SIGMOD 1987 | 索引核读（原文元数据、摘要或相关段；未计入深读） | 把长事务分解为可提交子事务和显式补偿；业务补偿的定义来自应用。 [原文](https://doi.org/10.1145/38713.38742) |
| E09 | Implementing Linearizability at Large Scale and Low Latency · Collin Lee 等 | 2015 · 正式，ACM SOSP 2015 | 索引核读（原文元数据、摘要或相关段；未计入深读） | RIFL 在服务器以请求标识及持久完成记录支持 RPC 重试去重；可作工具平台基线。 [原文](https://web.stanford.edu/~ouster/cgi-bin/papers/rifl.pdf) · [发表记录](https://doi.org/10.1145/2815400.2815416) |
| E10 | Guidelines for Human-AI Interaction · Saleema Amershi 等 | 2019 · 正式，ACM CHI 2019 | 索引核读（原文元数据、摘要或相关段；未计入深读） | 按初次使用、平常交互、系统有错及使用一段时间等阶段组织 18 条人机交互指南。 [原文](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/) · [发表记录](https://doi.org/10.1145/3290605.3300233) |
| E12 | Gaia2: Benchmarking LLM Agents on Dynamic and Asynchronous Environments · Romain Froger 等 | 2026 · 正式，ICLR 2026 Oral | 索引核读（原文元数据、摘要或相关段；未计入深读） | 可以在代理行动过程中注入环境事件和时间约束，测量与同步静态题不同的技能。 [原文](https://arxiv.org/abs/2602.11964) · [发表记录](https://openreview.net/pdf?id=9gw03JpKK4) |
| E13 | Async-RBench: Benchmarking Asynchronous Task Execution in LLM Agents · Detao Zeng 等 | 2026 · 预印本，arXiv v1 | 索引核读（原文元数据、摘要或相关段；未计入深读） | 从五个任务来源构造 200 个可执行任务，考察新到结果的有效性、时效性及是否需修改当前执行。 [原文](https://arxiv.org/abs/2610.32429v1) |
| E14 | Authorization Closure Graph: Minimal Repair for LLM Agents with Evolving User Instructions · Qingzhuo Wang 等 | 2026 · 预印本，作者注明在审 | 索引核读（原文元数据、摘要或相关段；未计入深读） | 把随指令变化的授权与依赖显式表示，以最小修改更新仍有效和已失效的授权。 [原文](https://arxiv.org/abs/2609.32428) |
| E15 / D05 | Benchmarking Task Takeover Across Agent Handoffs · Li, Wenyuan、Li, Guang 等 | 2026 · arXiv 公开稿，未核到正式论文集 | 正文深读 | 检查不同历史表示的接手方能否恢复证据并继续状态依赖的任务。 [原文](https://arxiv.org/abs/2610.36523v1) · [发表记录](https://arxiv.org/abs/2610.36523) |
| E16 | When Tools Fail, Agents Fabricate: Silent Failure and Verification-First Oversight in Tool-Using LLM Agents · Gün Kaynar 等 | 2026 · NeurIPS 2026 Workshop（作者版本注记，非主会） | 索引核读（原文元数据、摘要或相关段；未计入深读） | 在多步受控工具任务上区分硬性拒绝与部分数据等错误，测试先验证返回的监督器。 [原文](https://arxiv.org/abs/2611.28341v1) |
| E17 | Task Success Is Not Enough: Side-effect-Aware Evaluation of Tool-Using Language Model Agents · Jiaju Huang 等 | 2026 · 作者声明 NeurIPS 2026 Evaluations and Datasets Track 已接收 | 索引核读（原文元数据、摘要或相关段；未计入深读） | 在 201 个模拟邮件、日历和工单任务上分别检查目标满足与轨迹中的越界副作用。 [原文](https://arxiv.org/abs/2610.34167v1) |
| E18 / D09 | Failure-Transparent Agents: Benchmarking Post-Failure Reporting in Tool-Using Language Models · Junru Zhu 等 | 2026 · arXiv 预印本 | 索引核读（原文元数据、摘要或相关段；未计入深读） | 固定失败证据后再生成最终报告，区分虚假完成、可安全提供的部分帮助和恢复。 [原文](https://arxiv.org/abs/2609.35732v1) · [发表记录](https://arxiv.org/abs/2609.35732) |
| E19 | Coding Agents Don't Know When to Act · Thibaud Gloaguen 等 | 2026 · 正式，COLM 2026 | 索引核读（原文元数据、摘要或相关段；未计入深读） | FixedBench 用 200 项经人工验证无需代码变更的维护任务检验是否仍生成补丁。 [原文](https://arxiv.org/abs/2605.07769) · [发表记录](https://proceedings.colm.cc/paper_files/paper/2026/file/b328c5bd9ff8e3a5e1be74baf4a7a456-Paper-Conference.pdf) |
| E20 | AgentAbstain: Do LLM Agents Know When Not to Act? · Xun Liu 等 | 2026 · 至少已有公开预印本；未核到正式发表记录 | 索引核读（原文元数据、摘要或相关段；未计入深读） | 构造应当执行和应当停止的情境，分辨工具回执暴露触发条件后仍继续与根本未观测到。 [原文](https://arxiv.org/abs/2607.10059) |
| E21 | Where Did It Go Wrong? Process-Level Evaluation of Web Agents with Semantic State Tracking · Jiwan Chung 等 | 2026 · 至少已有公开预印本；未核到正式发表记录 | 索引核读（原文元数据、摘要或相关段；未计入深读） | WebStep 在 1,800 项开放式网页任务实例上跟踪页面语义状态，排除单靠最终答案复原过程的假设。 [原文](https://arxiv.org/abs/2606.15673) |
| E23 | One Success Isn't Reliability: Thinkingbox, a Sandbox and Benchmark for Agents in Stateful Business Workflows · Zhuochun Li 等 | 2026 · 至少已有公开预印本，v5；未核到正式发表记录 | 索引核读（原文元数据、摘要或相关段；未计入深读） | 用可复位业务状态核验任务、重复试次衡量稳定性，将偶然成功与可靠完成分开。 [原文](https://arxiv.org/abs/2608.19741v5) |

## 回答范围、信息流、交接与近期直接竞争

| 编号 | 论文与代表作者 | 年份与发表状态 | 阅读层次 | 纳入理由与原文 |
|---|---|---|---|---|
| D01 | Defeating Prompt Injections by Design · Debenedetti, Edoardo、Shumailov, Ilia 等 | 2025 · IEEE SaTML 2026 | 定向核查 | 检查将授权控制与非可信数据分开的条件及正常任务代价。 [原文](https://arxiv.org/abs/2503.18813v2) · [发表记录](https://doi.org/10.1109/SaTML68715.2026.00040) |
| D02 | PrivacyLens: Evaluating Privacy Norm Awareness of Language Models in Action · Shao, Yijia、Li, Tianshi 等 | 2024 · NeurIPS 2024 Datasets and Benchmarks | 定向核查 | 同一信息在不同社会场合的合宜性，用行动与口头规范对照。 [原文](https://arxiv.org/abs/2409.00138v3) · [发表记录](https://papers.nips.cc/paper_files/paper/2024/hash/a2a7e58309d5190082390ff10ff3b2b8-Abstract-Datasets_and_Benchmarks_Track.html) |
| D03 | CI-Work: Benchmarking Contextual Integrity in Enterprise LLM Agents · Fu, Wenjie、Qin, Xiaoting 等 | 2026 · ACL 2026 Industry Track | 正文深读 | 企业环境中的信息披露和任务效用可同时评分。 [原文](https://arxiv.org/abs/2604.21308v1) · [发表记录](https://aclanthology.org/2026.acl-industry.103/) |
| D04 | AgentCIScope: Grounded Contextual Integrity Evaluation for LLM Agents · Guo, Chengquan、Chen, Zhaorun 等 | 2026 · arXiv 预印本 | 定向核查 | 加入工作区中可核对的上下文，收紧单纯脱敏的贡献边界。 [原文](https://arxiv.org/abs/2610.19158v1) · [发表记录](https://arxiv.org/abs/2610.19158) |
| D06 | Incremental Summarization for Customer Support via Progressive Note-Taking and Agent Feedback · Wu, Yisha、Zhao, Cen Mia 等 | 2025 · EMNLP 2025 Industry Track | 正文深读 | 在线渐进客服笔记与实际人工处理时间提供真实部署对照。 [原文](https://arxiv.org/abs/2510.06677v2) · [发表记录](https://aclanthology.org/2025.emnlp-industry.140/) |
| D07 | When Absence Is Evidence: Evaluating Completeness-Sensitive Negative Reasoning in Large Language Models · Min, Byoungjae、Edemacu, Kennedy 等 | 2026 · arXiv 预印本 | 正文深读 | 配对测量证据中缺失何时支持否定，给出显式范围证书对照。 [原文](https://arxiv.org/abs/2608.04591v1) · [发表记录](https://arxiv.org/abs/2608.04591) |
| D08 | Quantifying Overclaiming Propensity in Frontier LLM Agents · Smyth, Nolan、Mantilla-Ramos, Yorguin-Jose 等 | 2026 · arXiv 预印本，未核到正式论文集 | 正文深读 | 把模型自述的全面审查与工具实测覆盖分开。 [原文](https://arxiv.org/abs/2609.20812v3) · [发表记录](https://arxiv.org/abs/2609.20812) |
| D10 | WebMall -- A Multi-Shop Benchmark for Evaluating Web Agents · Peeters, Ralph、Steiner, Aaron 等 | 2025 · SIGIR 2026 | 定向核查 | 自然商品目录中能用独立真值核实最低价和多站点查找。 [原文](https://arxiv.org/abs/2508.13024v3) · [发表记录](https://doi.org/10.1145/3805712.3808592) |
| D11 | MCP vs RAG vs NLWeb vs HTML: A Comparison of the Effectiveness and Efficiency of Different Agent Interfaces to the Web (Technical Report) · Steiner, Aaron、Peeters, Ralph 等 | 2025 · The Web Conference 2026，技术报告另有 arXiv 版 | 正文深读 | 固定商品任务，比较 HTML、MCP、RAG 及 NLWeb 的检索与成本。 [原文](https://arxiv.org/abs/2511.23281v1) · [发表记录](https://madoc.bib.uni-mannheim.de/72130/) |
| D12 | WideSearch: Benchmarking Agentic Broad Info-Seeking · Wong, Ryan、Wang, Jiawei 等 | 2025 · ICLR 2026 | 定向核查 | 整表与单项的度量差异，用于反驳仅提高项目召回即解决完整性。 [原文](https://arxiv.org/abs/2508.07999v2) · [发表记录](https://openreview.net/forum?id=Q7YUY7zGkZ) |
| D13 | Over-Searching in Search-Augmented Large Language Models · Xie, Roy、Gopinath, Deepak 等 | 2026 · EACL 2026 主会 | 定向核查 | 任务可直接回答时仍会过度搜寻，不能给所有问题统一增加证据预算。 [原文](https://arxiv.org/abs/2601.05503v2) · [发表记录](https://aclanthology.org/2026.eacl-long.361/) |
| D14 | Judging Before Propagation: Task-Graph Contextual Integrity for Multi-Agent Privacy · Wu, Hengyu、Delattre, Blaise 等 | 2026 · arXiv 预印本 | 定向核查 | 已有工作在任务图中评判信息传播的合宜性。 [原文](https://arxiv.org/abs/2610.39532v1) · [发表记录](https://arxiv.org/abs/2610.39532) |
| D15 | MNC: Scope-Bound Semantic Declassification for Private LLM-Agent Communication · Xu, Jinghan、Fan, Longze 等 | 2026 · arXiv 预印本 | 定向核查 | 以作用域控制 Agent 间私有信息的语义释放。 [原文](https://arxiv.org/abs/2608.01719v1) · [发表记录](https://arxiv.org/abs/2608.01719) |
| D16 | Mind the Sim2Real Gap in User Simulation for Agentic Tasks · Zhou, Xuhui、Sun, Weiwei 等 | 2026 · COLM 2026（会议录用名单） | 定向核查 | 比较 Agent 系统在真人与模拟器对话上的测量差异。 [原文](https://arxiv.org/abs/2603.11245v2) · [发表记录](https://colm.eventhosts.cc/Conferences/2026/AcceptedPapers) |
| D17 | On Evaluating User Simulators for Interactive Agents · Zhou, Hengguang、Hsu, I-Hung 等 | 2026 · arXiv 预印本 | 定向核查 | 近期以交互 Agent 的代理测量为对象核查用户模拟器。 [原文](https://arxiv.org/abs/2611.24892v2) · [发表记录](https://arxiv.org/abs/2611.24892) |
| D18 | Large Language Models Can Solve Real-World Planning Rigorously with Formal Verification Tools · Hao, Yilun、Chen, Yongchao 等 | 2024 · NAACL 2025 主会 | 定向核查 | 求解器辅助旅行规划，处理不可满足的自然语言约束。 [原文](https://arxiv.org/abs/2404.11891v3) · [发表记录](https://aclanthology.org/2025.naacl-long.176/) |
| D19 | ArguShield: Enforcing Minimum-Necessary Disclosure in Tool-Calling LLM Agents · Fu, Ying、Fu, Yulong | 2026 · arXiv 预印本 | 定向核查 | 围绕工具参数最少必要信息执行防御，普通最小化已有人研究。 [原文](https://arxiv.org/abs/2611.30360v1) · [发表记录](https://arxiv.org/abs/2611.30360) |
| D20 | ClosureBench: A Benchmark for Reasoning under Closure Assumptions · Belardinelli, Francesco、Corradini, Flavio 等 | 2026 · NeSy 2026，会议日程收录 | 定向核查 | 结合局部与全局闭合规则，检验否定与未知，直接限制空结果课题。 [原文](https://arxiv.org/abs/2611.26335v1) · [发表记录](https://2026.nesyconf.org/program/) |
| D21 | Bayes-Sufficient Compression Is Not Enough: How Does Communication Help Multi-Agent Systems? · Xie, Yi、Zhou, Zhanke 等 | 2026 · NeurIPS 2026，官方海报名单 | 定向核查 | 将接收者增益与协议成本合并，已有强通信策略。 [原文](https://arxiv.org/abs/2610.03769v1) · [发表记录](https://neurips.cc/virtual/2026/poster/155601) |
| D22 | Semantic Context Handoff with On-Demand Evidence for Long-Horizon Agents · Zheng, Guolong、Hou, Chen 等 | 2026 · arXiv 公开稿 | 定向核查 | 用可寻址档案和按需恢复支持长程交接。 [原文](https://arxiv.org/abs/2611.24357v1) · [发表记录](https://arxiv.org/abs/2611.24357) |
| D23 | Tool Retrievers Are Underestimated: Annotation Expansion Reveals True Capability · Zhu, Yanyu、Zhang, Chenheng 等 | 2026 · arXiv 公开稿 | 定向核查 | 扩充可替代标签并做端到端比较。 [原文](https://arxiv.org/abs/2609.08327v1) · [发表记录](https://arxiv.org/abs/2609.08327) |
| D24 | Latency-Quality Routing for Functionally Equivalent Tools in LLM Agents · Chu, Kexin、Xiang, Dawei 等 | 2026 · arXiv 公开稿 | 定向核查 | 考察假定功能等价后的延迟和质量权衡。 [原文](https://arxiv.org/abs/2605.14241v2) · [发表记录](https://arxiv.org/abs/2605.14241) |
| D25 | Ask, Relax, or Act? Evaluating Actionable Indeterminacy in LLM Preference Reasoning · Li, Ang、Lin, Yue 等 | 2026 · arXiv 公开稿 | 定向核查 | 区分偏好未知但动作已确定，以及需要澄清或放宽约束。 [原文](https://arxiv.org/abs/2610.03102v1) · [发表记录](https://arxiv.org/abs/2610.03102) |
| D26 | Who Guards the Benchmarks? Automated Auditing of LLM Agent Benchmarks · Tu, Xinming、Wang, Tianze 等 | 2026 · COLM 2026（定稿） | 定向核查 | 跨任务材料的联合协议审计，约束工程问题的新颖性。 [原文](https://arxiv.org/abs/2604.24955v2) |
| D27 | Automated Benchmark Auditing for AI Agents and Large Language Models · Wang, Junlin、Bianchi, Federico 等 | 2026 · arXiv 公开稿 | 定向核查 | 已用独立问题核实及排名变化研究基准有效性。 [原文](https://arxiv.org/abs/2605.26079v2) · [发表记录](https://arxiv.org/abs/2605.26079) |
| D28 | Knowing When the Evidence Is Enough: Requirement-Directed Search with Horn-Closure Certificates · Zhang, Xinyu、Sun, Weiwei | 2026 · arXiv 预印本 | 正文深读 | 以实体核对和 Horn 闭包判断所需事实是否齐备，并与固定同一证据的强模型作比较。 [原文](https://arxiv.org/abs/2610.34684v1) |

## 来自数据库、信息检索、测试和统计决策的研究

| 编号 | 论文与代表作者 | 年份与发表状态 | 阅读层次 | 纳入理由与原文 |
|---|---|---|---|---|
| X01 | Obtaining Complete Answers from Incomplete Databases · Alon Y. Levy | 1996 · VLDB 1996 | 定位阅读 | 指定哪些关系部分已全，决定哪些查询可获完整回答。 [原文](https://www.vldb.org/conf/1996/P402.PDF) |
| X02 | Identifying the Extent of Completeness of Query Answers over Partially Complete Databases · Simon Razniewski 等 | 2015 · SIGMOD 2015 | 定位阅读 | 用已知完整性条件识别能够保证完整的答案范围。 [原文](https://doi.org/10.1145/2723372.2750544) |
| X03 | Optimal Aggregation Algorithms for Middleware · Ronald Fagin、Amnon Lotem、Moni Naor | 2003 · Journal of Computer and System Sciences，期刊版 | 定位阅读 | 有序访问和单调评分给出何时可停止的严格基线。 [原文](https://arxiv.org/abs/cs/0204046) · [发表记录](https://doi.org/10.1016/S0022-0000(03)00026-6) |
| X04 | Beyond Accuracy: Behavioral Testing of NLP Models with CheckList · Marco Tulio Ribeiro 等 | 2020 · ACL 2020 主会 | 定位阅读 | 最小功能、不变性和方向性测试帮助区分措辞改变与义务改变。 [原文](https://aclanthology.org/2020.acl-main.442/) |
| X05 | Consistent Estimators for Learning to Defer to an Expert · Hussein Mozannar、David Sontag | 2020 · ICML 2020 | 定位阅读 | 联合学习预测和转给专家的决策，专家能力和决策成本影响边界。 [原文](https://proceedings.mlr.press/v119/mozannar20b.html) |
| X06 | Sufficient Context: A New Lens on Retrieval Augmented Generation Systems · Hailey Joren 等 | 2025 · ICLR 2025 | 定位阅读 | 区分已经检到足够上下文与生成器仍答错。 [原文](https://proceedings.iclr.cc/paper_files/paper/2025/hash/33dffa2e3d2ab74a783d1a8c292f66d9-Abstract-Conference.html) |
| X07 | Event Semantic Classification in Context · Haoyu Wang 等 | 2024 · Findings of EACL 2024 | 定位阅读 | 事件在上下文中的状态性等语义维度为目标义务的语言分析提供基础。 [原文](https://aclanthology.org/2024.findings-eacl.94/) |
| X08 | Your LLM Agents are Temporally Blind: The Misalignment Between Tool Use Decisions and Human Time Perception · Yize Cheng 等 | 2026 · Findings of ACL 2026 | 定位阅读 | 研究人对时间的理解与 Agent 如何据此调用工具之间的失配。 [原文](https://aclanthology.org/2026.findings-acl.1848/) |
| X09 | AgentAsk: Multi-Agent Systems Need to Ask · Bohan Lin 等 | 2026 · ACL 2026 主会 | 定位阅读 | 系统研究 Agent 根据缺失信息向其他 Agent 提问。 [原文](https://aclanthology.org/2026.acl-long.1294/) |
| X10 | Compiling and Benchmarking Task-State Horizons for Embodied Agents · Meiqi Wang、Shichao Li | 2026 · arXiv 预印本 | 定位阅读 | 具身任务中显式编译随时间变化的状态要求，提供形式化对手。 [原文](https://arxiv.org/abs/2608.08036) |
| X11 | AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents · Edoardo Debenedetti 等 | 2024 · NeurIPS 2024 Datasets and Benchmarks | 定位阅读 | 在被测工具环境中同时衡量正常任务与授权边界，用于防御效果对照。 [原文](https://proceedings.neurips.cc/paper_files/paper/2024/hash/97091a5177d8dc64b1da8bf3e1f6fb54-Abstract-Datasets_and_Benchmarks_Track.html) |

## 主索引之外用于反驳候选的 21 篇论文

本表回答另一个问题：在初筛和深读之后，哪些补查材料改变了候选判断？以 2026 年 12 月 10 日的四支检索记录为范围，将 arXiv 版本、论文集页面、方法别名和 PDF 对齐到作品的规范题名，再与 104 篇主索引逐项去重。以下 21 篇只作补充索引，均未追加计作 28 篇深读。厂商博客、GitHub 议题及数据更新日志单列为工程或资料证据，不算作论文。表内“预印本”表示本次核实了该版本公开且作者可辨，尚未取得独立的正式论文集证据；它不代表已确认稿件没有在其他地点发表。[主索引机器记录](evidence/corpus.json) · [工具检索](evidence/tools_search.md) · [交互检索](evidence/interaction_search.md) · [执行检索](evidence/execution_search.md) · [范围复查](evidence/scope_search.md)

### 工具发现、失效后恢复与证据来源

| 规范题名 | 作者、年份与核实状态 | 对候选的反证及出处 |
|---|---|---|
| MagicSelector: Joint Optimization for Agent Tool Selection via Counterfactual Decomposition and Progressive Reranking | HONOR Agentic Search Team，Zhengzong Chen 等，2026；预印本 | 已组合反事实任务分解、渐进重排与动态 Top-K。只在新框架里重训工具排序器并不能建立用户条件会让同一工具对的可替代性翻转。[原文](https://arxiv.org/abs/2607.17751) |
| When Tools Fail: Benchmarking Dynamic Replanning and Anomaly Recovery in LLM Agents | Dongsheng Zhu 等，2026；预印本 | **ToolMaze** 是此文的基准名。它以不同拓扑、故障和可选路径测试是否能重规划；发现环境变化后重新选择工具已有直接比较。[原文](https://arxiv.org/abs/2606.05806) |
| AdaPlanBench: Evaluating Adaptive Planning in Large Language Model Agents under World and User Constraints | Jiayu Liu 等，2026；COLM 2026 官方录用名单 | 环境或用户约束在计划违反它们时逐步披露。由新反馈决定修订行动已被独立测过。但违反后才揭示约束的设置不足以决定一般情况下应先问人还是查工具。[原文](https://arxiv.org/abs/2606.05622) · [COLM 录用名单](https://colm.eventhosts.cc/Conferences/2026/AcceptedPapers) |
| Evidence-Guided Recovery for AI Agents with Ambiguous Tool Outcomes and Partial Execution | Genliang Zhu 等，2026；预印本 | 区分失败、已提交或仍在执行的工具动作，结合剩余义务、可用验证手段和终态证据。简单提出“遇到模糊回执应查再重试”缺独立新意。[原文](https://arxiv.org/abs/2610.41453) |
| Evidence Laundering: Deep Research Agents Mistake Correlated Sources for Independent Evidence | Ruihua Zhou 等，2026；EMNLP 2026 主会 | 已在深度研究任务中测试把相关来源误当成独立证据。若候选只计算返回了同一结论的工具数，就混入了论文所揭示的效应。[正式论文与出版记录](https://aclanthology.org/2026.emnlp-main.509/) |
| Copies or Sources? Measuring How LLM Aggregators Count Restated Evidence in Multi-Agent Systems | Jianxin Gao 等，2026；预印本 | 固定底层观察，改变同一观察被转发和复述的次数，再从汇总信念推断复述被当成多少份额外证据。把消息去重作为贡献会与它直接重叠。[原文](https://arxiv.org/abs/2610.06192) |
| ProvenanceGuard: Source-Aware Factuality Verification for MCP-Based LLM Agents | Ander Alvarez 等，2026；预印本 | 在 MCP 回执中保留工具、来源和原始返回，对回答的原子命题逐项核查来源。用 MCP 轨迹识别引错来源已经有成型方法。[原文](https://arxiv.org/abs/2606.18037) |

### 澄清、交接及错误状态

| 规范题名 | 作者、年份与核实状态 | 对候选的反证及出处 |
|---|---|---|
| Beyond expert users: agents should help users construct preferences, not just elicit them | Irena Saracay、Ludwig Schmidt、Carlos Guestrin，2026；COLM 2026 官方录用名单 | 用户可能尚未形成偏好。论文以解释和示例帮助用户形成偏好，并在购物场景测量后续决定；“先多问用户”不是普适基线。[原文](https://arxiv.org/abs/2606.30863) · [COLM 录用名单](https://colm.eventhosts.cc/Conferences/2026/AcceptedPapers) |
| SecondChance: Benchmarking Reliable Error Recovery in AI Agents | Atahan Dokme、Adar Avsian、Larry Heck，2026；预印本 | 从实际任务尝试留下的 Agent 错误处恢复，比较不给提示、指出错误、定位及指导修复等条件。纠正局部错误与后来完成全任务已有分别计量。[原文](https://arxiv.org/abs/2611.31586) |
| Cleaning an Agent's History Hurts When the World Still Holds the Error | Egor Pakhomov 等，2026；预印本 | 固定中途错误后的世界，操纵传给接手者的历史，还交叉修改写入是否真实发生、回执怎样报告。测“摘要更正后外部状态是否也变了”已有直接实验。[原文](https://arxiv.org/abs/2611.14654) |
| Risk-Aware Decision-Making in LLM Agents: Evaluating Abstention, Verification, and Evidence Freshness | Hamed Razavi，2026；预印本 | 操纵证据时效、干预事件与可选动作，比较执行、核验、澄清和弃答。再评估“时间久了是否应先核验”须证明现有设计不能解释新实验。[原文](https://arxiv.org/abs/2612.05236) |
| DelegationBench: Measuring When AI Agents Should Ask Before Acting | Shiva Pochampally，2026；预印本 | 改变单项风险、可逆性、可见者或是否获得请求，比较行动前问许可、问缺失信息、执行、拒绝。普通“什么时候先问”已有成对测试；人工规则也可能在平均分和配对变化上表现不同。[原文](https://arxiv.org/abs/2610.05532) |
| Receiver-Conditioned Latent Communication gives 94% CacheBack | Maximillian Rossi 等，2026；预印本 | CacheBack 让接收者的本地需求参与选择要传输的 KV 状态。在这个层面已有接收者感知的压缩，不能把相同设计泛称为首创；语言摘要引用和业务读取权限另需证据。[原文](https://arxiv.org/abs/2609.32046) |
| Read-First and Role-Gated Context Federation for Multi-Agent LLM Systems: A Controlled Multi-Model Comparison with Point-to-Point Messaging | Ryan Valdivia-Segovia 等，2026；IJACSA 17(10) | 把按角色读取与点对点传输放在可控制的模型研究中，并加入匹配的策略执行和日志对照。不能只对比缺控制点的实现，就把观察差异归给“接手时用指针”。[正式出版页](https://thesai.org/Publications/ViewPaper?Code=IJACSA&Issue=10&SerialNo=94&Volume=17) · [DOI](https://doi.org/10.14569/IJACSA.2026.0171094) |
| Cost-Based Pragmatic Inference about Referential Expressions | Judith Degen、Michael Franke、Gerhard Jäger，2013；Cognitive Science Society 年会论文集 | 通过人工指称理解和生成实验，检验表达成本及听者对指称对象的推断。面向接收者取舍表达成本有语言学先例；该研究并未测量工具权限或 Agent 交接。[作者全文](https://alpslab.stanford.edu/papers/2013DegenFrankeEtAl.pdf) · [正式卷期条目](https://escholarship.org/uc/item/1td8n2r7) |

### 比较域、目标持续性与跨域先例

| 规范题名 | 作者、年份与核实状态 | 对候选的反证及出处 |
|---|---|---|
| Completeness of Queries over Incomplete Databases | Simon Razniewski、Werner Nutt，2011；Proceedings of the VLDB Endowment 4(11) | 从已知完整的表范围判断某项查询能否返还完整答案。查询相对完整性已有形式理论，本轮主库的 2015 年 SIGMOD 工作是另一篇作品。[PVLDB 原文](https://www.vldb.org/pvldb/vol4/p749-razniewski.pdf) |
| DeepSearchQA: Bridging the Comprehensiveness Gap for Deep Research Agents | Nikita Gupta 等，作者报告标为 2025-12-11，arXiv 于 2026-01-28 发布；已核到技术报告和预印本 | 对多个领域的搜索任务评判是否给出完整答案集合，也记录过早停止和用过多低置信项换取高召回。仅为“代理广泛搜索”加覆盖评价不能独立立题。[原始报告](https://storage.googleapis.com/deepmind-media/DeepSearchQA/DeepSearchQA_benchmark_paper.pdf) · [arXiv 版本记录](https://arxiv.org/abs/2601.20975) |
| BDI Agent Architectures: A Survey | Lavindra de Silva、Felipe Meneguzzi、Brian Logan，2020；IJCAI 2020 Survey Track | 综述信念、愿望、意图以及目标类型。区分实现目标与维护目标有长期代理规划背景，不能仅靠换成自然语言或 MCP 重新主张这一分类。[IJCAI 正式论文](https://ijcai.org/proceedings/2020/684) |
| The Different Readings of Wieder ‘Again’: A Structural Account | Arnim von Stechow，1996；Journal of Semantics 13(2) | 事件再次发生与恢复某状态的读法已有专门语言学研究。新事件是否为用户预期交付，仍需真实动作语境及可区分的验收条件。[正式论文](https://doi.org/10.1093/jos/13.2.87) · [原刊目录](https://academic.oup.com/jos/issue/13/2) |
| ProductWebBench: Evaluating Website Continuity Beyond Task Completion | Jiajun Wu 等，2026；预印本 | 在真实前端仓库的分阶段修改中，同时检查新需求及先前功能是否仍然有效。以“达到后又退化”替换单调里程碑已有可执行近邻。[原文](https://arxiv.org/abs/2610.31118) |
| EComAgentBench: Benchmarking Shopping Agents on Long-Horizon Tasks with Distributed Hidden Intent | Zeyao Du、Tong Li、Haibo Zhang，2026；EMNLP 2026 Industry Track | 将隐含购物意图分布在用户查询、可查档案与澄清答复中，核对最后商品是否符合条件。购物场景下主动发现用户需要什么已有直接工作；货源比较域是否完备须另作辨识。[原文](https://arxiv.org/abs/2606.17698) · [正式论文与出版记录](https://aclanthology.org/2026.emnlp-industry.61/) |

去重时，版本条件工具发现已归 T13，HyperAgent 归 T16，Morae、WebLINX 分别归 I17、I20，MuddleBench 归 I16，Certify 归 D28。DynaRev 的交互和执行分支记录同样只算一篇。一个课题在多个检索分支反复出现，意味着它能从不同方向限制候选主张，不会增加独立文献数量。[主索引与分支对应](evidence/corpus.json)
