# 从语义解析到有状态工具调用链

## 后续实验引出的第四条文献线：基准移植如何保持可比性

这条线来自本轮 MCPMark 前缀重放中的自然版本差异。*Harbor Adapters and Harbor-Index* 附录 D.3–D.6 记录了移植的代码和人工复核、匹配配置下的重复 parity 实验，以及无法等同原评测时的逐项说明。它已经明确提出“移植后仍测量同一对象”的问题。*SWE-Bench+* 已经把任务报告中含解法与弱测试分开研究，并提供检测思路。ABA 从单项任务审规格、环境和判分；自动轨迹扫描则从运行日志发现验收、猜测和工具问题。存在原生版本时，补上题面增删、可见素材和验收对象的可复算对应，是本轮实际探索的较窄差别。没有与这些系统做持出集对比。[Harbor 附录](https://arxiv.org/html/2609.04298v1) · [SWE-Bench+](https://arxiv.org/abs/2410.06992) · [ABA](https://arxiv.org/abs/2605.26079) · [自动轨迹审计](https://arxiv.org/abs/2607.27518)

从 NLP 角度，NLI 的 hypothesis-only 实验提供了防止误读的先例：数据收集过程可能产生能被简单规则利用的线索，要另测特定模型是否依赖这些线索。CheckList 把预期不变的变换和应改变结果的干预分别用于行为测试。本轮用自然计算次序、合法拆题、补入列表和移去数据表将两种检验落到可执行任务。作者维护 Terminal-Bench 与 τ³ 的版本修订也表明，规格改变有时是在纠正原任务；是否属于问题要根据声称评测的能力判定。[NLI 标注痕迹](https://arxiv.org/abs/1803.02324) · [CheckList](https://aclanthology.org/2020.acl-main.442/) · [Terminal-Bench 修订](https://www.tbench.ai/news/terminal-bench-2-1) · [τ³ 修订](https://taubench.com/blog/tau3-task-fixes.html) · [逐候选近邻核对](NOVELTY_CHECK.md)

**三个容易重复已有工作的主张可以先排除。** 跨轮引用中间结果已有显式程序和消融实验；不同工具序列得到同一答案已有可执行评分；即便终态正确，检查变更前是否获得必要证据，也已有直接的 Agent 研究。值得继续检验的差别是：**用户的语言是否改变了必须查什么，以及这些额外调用能否改变实际任务质量或成本**。对于参数绑定，还要解释同类型候选如何从语言和上下文消歧。仅解决复制长字符串的错误不足以覆盖这个问题。[SMCalFlow](https://aclanthology.org/2020.tacl-1.36/) · [NESTFUL](https://aclanthology.org/2025.emnlp-main.1702/) · [Near-Miss](https://arxiv.org/html/2603.29665v1)

## 范围与证据

2026-12-10 检索 ACL Anthology、ICML/ICLR 论文集、arXiv、ACM、作者仓库和 OpenAPI 规范。第一轮按数据流、指代、语义等价和嵌套 API 查找先例。第二轮反向检索主动查询、证据充分性、流程要求、程序验证和自然任务中的反例，并沿 ToolGuard → Near-Miss、HotpotQA → DiRe、SMCalFlow → Value-Agnostic 三条明确关联深读。下文标明正文表、附录、源码或仅有摘要/项目页的证据。检索属于围绕候选主张的范围综述，无法据此证明领域内不存在相同工作。[第一轮检查点](notes/literature_round_1.md) · [第二轮检查点](notes/literature_round_2.md) · [本地核验的 PDF/源码哈希](notes/literature_sources.json)

此前 Phase I–IV 的 Atlas/Dynamic 结果已经表明，参考路径上的局部排名损害可以与候选净收益并存，AllTools 也受执行能力制约。上一轮提出部分办理、集体指代和澄清时披露，已对“替代路径”“错绑实体”等方向列出近邻。本轮沿不同的评测单位继续追问：一条可执行链的参数来源、在同一观察下可否合理停止、以及哪些成功轨迹应被计入。现有实机正对照包括两款 PCL 模型完成两轮依赖协议测试、GLM 经真实文件和计算 Server 完成一次跨服务交接，以及 DGX 对一项文件任务通过官方验证。它们提供本轮 pilot 的起点，不能估计自然任务的依赖错误率。[早期总结](../mcp-routing-inertia/reports/phase4/RESEARCH_FINDINGS.md) · [上一轮综述](../research_exploration/LITERATURE_REVIEW.md) · [上一轮取舍](../research_exploration/REJECTED_IDEAS.md) · [API 记录](../mcp-universe-lab/API_COMPATIBILITY.md) · [实机基准](../mcp-universe-lab/BENCHMARK_REPORT.md)

## 一、什么应当从上一步带到下一步

| 来源与查阅范围 | 原论文或实现里的区别 | 对本项目的影响 |
|---|---|---|
| SMCalFlow，TACL 2020。正文 §3–4、实验表 1–4、复现脚注、leaderboard 源码 | 一轮话语生成对现有 dataflow graph 的扩展。`refer` 用约束和显著性选择旧节点，`revise` 复制需要修改的计算并共享其余子图。实验中的显著性检索使用手工启发式。表 2 test 中 dataflow/inline 全部轮次 66.5/60.6，含引用轮次为 57.4/46.5。 | 将历史变为可指称节点和按类型检索已经有实验支持。适配 MCP 时真正需要解决的是多个同类型、同角色候选共存。公开评分代码同时返回规范化 Lispress 相等和含 gold 指代正确标记的变体；论文指出完整内部显著性模型未发布。[论文](https://aclanthology.org/2020.tacl-1.36/) · [固定版本实现](https://github.com/microsoft/task_oriented_dialogue_as_dataflow_synthesis/blob/bbd16fe69687b1052a7b5937ee7d20b641f2e642/src/dataflow/leaderboard/evaluate.py) |
| Value-Agnostic Conversational Semantic Parsing，ACL 2021。正文 §2、表 1–3 | 生成动作时分离函数、类型与实体值。训练集 33k 对话时，SMCalFlow 验证 exact match 为 80.4；value-dependence 消融 79.4，去掉 history 为 73.8，历史改线性编码仍有 80.2。 | 不能将结构系统对无历史模型的全部优势归于图结构。绑定形式、类型过滤、值复制、历史长度应分别比较；数字对应验证集 exact match。[论文与表 2](https://aclanthology.org/2021.acl-long.284/) |
| NESTFUL，EMNLP 2025。正文 §3–5、表 1–2、图 6，另核 IBM 数据卡 | MathQA 与 StarCoder2-Instruct 产生可执行链，`$var_k.field$` 表示先前输出。直接提示下，表 1 的 GPT-4o 三样例 Full Match 为 0.28、Win Rate 为 0.60；前者检查整条序列，后者检查执行结果。该行差值不能逐例解释为有效替代路径占比。图 6 单列多来源汇合的情形。 | 强对照应含变量引用、结果验证、扇入掩码和新名字/值。报告采用正式 PDF 的具体模型行；早期预印本和某些项目页上的总体数字版本不同。就此次访问而言，论文给出的 GitHub 仓库 API 返回 404，IBM Hugging Face 官方数据卡可读。[正式论文](https://aclanthology.org/2025.emnlp-main.1702/) · [数据与样例](https://huggingface.co/datasets/ibm-research/nestful) |
| ToolSandbox，Findings NAACL 2025。正文与附录 A，源码 `evaluation.py` | 观察状态快照、对话历史和里程碑的偏序。实现中的 `tool_trace_dependant_similarity` 可从先前快照提取工具返回值，允许多种归一化表达，再与后续调用参数或回复比较。 | 同一条查询输出是否进入下游参数已有可执行接口。它允许手写 extractor，尚需衡量没有已知正确来源时，怎样可靠选出候选、保留多个等价来源。里程碑默认在缺省边表时会形成链，顺序自由度取决于任务定义。[论文](https://aclanthology.org/2025.naacl-findings.65/) · [固定版本实现](https://github.com/apple/ToolSandbox/blob/c8571d7854316d2e1c5f288e59fe1e34e53f6dd1/tool_sandbox/common/evaluation.py#L481) |

已有标准也提供可替代实现。OpenAPI 3.1.1 的 Link Object 可以从响应的 JSON Pointer 取值传给下一操作；Arazzo 1.1.0 将显式先决步骤、输出引用产生的隐式先决关系、成功判据及失败分支纳入工作流。前者描述设计时已知的关系，后者要求有已编写的工作流。测“从语言或运行结果恢复未知关系”时，应注明哪些边是环境公开的，哪些只在评测端可见。[OpenAPI §4.8.20](https://spec.openapis.org/oas/v3.1.1.html#link-object) · [Arazzo §5.8.5.2](https://spec.openapis.org/arazzo/v1.1.0.html)

相邻 Agent 证据包括 ACL 2025 ToolHop 的 query-driven 工具生成、实际执行和详细反馈，ICML 2024 LLMCompiler 的规划、依赖调度和并行执行，以及 AgentEscapeBench 作者公开版 §2–4 对长程 DAG 的受控评测。这三项分别提供任务来源、调度和交互深度对照；单纯改用多工具或 DAG 不足以区分贡献。Looped Language Models 一项 2026 预印本还在固定参数下改变递归深度，并在事先选定的 500 条 NESTful 子集上研究推理计算。其内部迭代不能由闭源 API 的输出 token 上限等价实现。[ToolHop](https://aclanthology.org/2025.acl-long.150/) · [LLMCompiler](https://proceedings.mlr.press/v235/kim24y.html) · [AgentEscapeBench](https://arxiv.org/html/2605.07926v1) · [Looped Language Models §4.3](https://arxiv.org/html/2608.18171v1)

## 二、什么时候证据足以停止查询

| 邻近研究 | 已经回答的问题 | 迁移后需额外区分的变量 |
|---|---|---|
| HotpotQA，EMNLP 2018；Min 等，ACL 2019；DiRe，EMNLP 2020 | 句级支持标注用于比较与桥接问题。Min 等以单段模型和人工检查揭示仅凭部分材料也能回答的题。DiRe 正文正式定义真二分：若模型在去掉不同支持子集后的输出仍能经简单操作拼成目标，则该探针可检出 disconnected reasoning。其 contrastive support sufficiency 还加入缺证据负例和长度匹配的充分例。 | 有两条支持标注不能证明两次实时查询都是必需。反事实删除及等长替换可以提高诊断质量，仍需限定允许的背景知识、同义证据源和材料泄漏。[HotpotQA](https://aclanthology.org/D18-1259/) · [Min 等](https://aclanthology.org/P19-1416/) · [DiRe §3–5、附录 A](https://aclanthology.org/2020.emnlp-main.712/) |
| CofCA、Sufficient Context，均为 ICLR 2025；Adaptive-RAG，NAACL 2024 | CofCA 通过事实与反事实材料、分步 QA 评估组合推理。Sufficient Context 为检索片段标充分性，并利用充分性与答案置信度实现选择性作答。Adaptive-RAG 则按问题复杂度学习选择零检索、单步或迭代策略。 | 同一静态问题可以因首条工具结果不同而有不同停止点；给定证据已能答时，用户说“仍要各核对一遍”又可改变办理义务。因此比较项应含前置分类、每次调用后重判证据、固定全查及短路规则。[CofCA](https://proceedings.iclr.cc/paper_files/paper/2025/hash/2628d4d3b054c2d7ad33ab03435204f4-Abstract-Conference.html) · [Sufficient Context §3–5](https://proceedings.iclr.cc/paper_files/paper/2025/file/33dffa2e3d2ab74a783d1a8c292f66d9-Paper-Conference.pdf) · [Adaptive-RAG](https://aclanthology.org/2024.naacl-long.389/) |
| ToolGuard，EMNLP 2025 Industry；Near-Miss，GEM 2026 workshop；PolicyGuide，arXiv v2 2026 | ToolGuard 从业务规范生成动作守卫。近同团队的 Near-Miss 离线重放守卫，逐个检查变更前是否读到所需信息，允许任何等效只读工具。50 个航空任务、每任务四次，论文报告含变更调用的轨迹中约 8–17% 出现 near-miss。PolicyGuide 将长期域级规范转换为图并跨轮追踪未满足步骤，也覆盖在读操作或对话环节发生的遗漏。 | 发布“终态正确却漏查”“多个工具可以给同样证据”或“全过程跟踪”将直接遇到竞争。剩余假设只能更窄：当次用户约定、已观测的事实和合法替代来源能否共同决定下一查询；同义改写和流程措辞应交叉留出。[ToolGuard](https://aclanthology.org/2025.emnlp-industry.41/) · [Near-Miss §3.2、表 2](https://arxiv.org/html/2603.29665v1) · [PolicyGuide v2](https://arxiv.org/html/2608.19861v2) |
| Boolean certificate、Stochastic Boolean Function Evaluation（SBFE）；SOP-Bench，KDD 2026 | 已知布尔函数与部分输入时，若所有兼容完成给出同一值，当前观测已经构成 certificate。SBFE 研究独立输入给定分布与每次测试成本时的低期望成本评估。SOP-Bench 则展示工业流程的文本、可执行工具及预期结果。 | 布尔证书给出小规模闭世界的可计算 oracle。它只确定答案，用户要求的审计步骤还需独立建模。复杂 SOP 的规模显示实际流程需求，但不能代替这个窄问题在自然文本中的实例分布。[决策树综述](https://homepages.cwi.nl/~rdewolf/publ/other/tcs.pdf) · [SBFE](https://doi.org/10.1145/2876506) · [SOP-Bench](https://doi.org/10.1145/3770855.3817538) |

用一个可手算的场景区分指标。假设用户问“两地是否都开放”，两个独立 Server 分别返回布尔值，先查的一地已关闭。任何兼容世界的答案都是“否”。若用户改成“即使一地已关闭也分别核对两地并记录”，第一条结果依然决定同一布尔答案，却无法满足第二个请求。只报正确率会漏掉流程遗漏，始终奖励查两次又会把首个问题的合理短路记错。若平台一次查询已返回两地的最新状态，还需区分“核对两个事实”和“向两个指定来源分别确认”；这两种要求也不等价。这是本文推导的实验例子。

## 三、怎样给不同但正确的调用链计分

Pasupat 与 Liang 从弱监督语义解析出发，以虚构表格和人工标注的 denotations 过滤在原表上碰巧正确的程序。Zhong 等则以已知 gold SQL 代替每个世界的人工答案，通过改动列、谓词和常数等生成邻近查询，选择可以区分它们的一组数据库。固定程序在所有选定世界都与参考输出相同，给出语义正确性的有限测试上界。作者用 21 份 Spider 系统提交检验度量；正式论文表 2 单库 denotation 的假阳性率均值为 6.5%，同文附录也讨论随机生成器很难覆盖特定计数边界。代码让每个预测在同 schema 的多个数据库上执行，并依据 gold SQL 是否含 ORDER BY 决定行序比较。三个要素可复用：反例世界构造、合法输出等价关系、独立来源的预测。[虚构世界论文](https://arxiv.org/abs/1606.06900) · [SQL 论文与附录](https://aclanthology.org/2020.emnlp-main.29/) · [可执行判分源码](https://github.com/taoyds/test-suite-sql-eval/blob/e97acc546ecbee8fa27fa8dbf025ef61493a876c/exec_eval.py#L184)

对交互策略必须重新界定对象。冻结已含具体 ID 的动作串、冻结可以重新绑定输入的程序、让同一模型在另一个世界重新观察并决策，会产生三种不同研究问题。使用副作用检查也已有直接近邻。2026 的 AppWorld/WorkArena verifier 审计以独立终态检查确认部分未请求的额外修改；VerifierBench 的作者项目页以隐藏正负例评估模型编写的 verifier，发布页当时将代码和数据标为待放出。仅有抽象或项目页支持的两项列作竞争线索，未复跑其系统。[verifier 审计 v3](https://arxiv.org/abs/2610.09142) · [VerifierBench 项目说明](https://verifierbench.github.io/)

同类风险能在公开数据上看到。IBM NESTFUL 数据卡的首个样本 `3a4b7b77-f0a1-4537-8623-432023f545bb` 中，向 80 L、含量 25% 的溶液加入 20 L 纯组分，参考链算出组分量 40，恰好也是百分数 40。若构造另一道题将添加量改为 10 L，则直接搬用这条算式只得 30，而浓度为 30/90 ≈ 33.33%。这是本次对一个公开样例的人工复核，用于说明“将针对原题的正确解当作通用策略”会改变评测对象。它没有证明原题评分有错，也没有产生模型错误率。[IBM 数据卡](https://huggingface.co/datasets/ibm-research/nestful)

## 当前可检验的窄贡献

1. **按语言约定控制查证与停止。** 在事实相同的配对中，分别标注事实是否已确定、来源核对是否完成、终答及额外调用成本。证书作为评测 oracle；训练或推理时是否需要它是独立技术决策。最强竞争是 Near-Miss 与 PolicyGuide。
2. **可执行的来源消歧。** 让同类型不同实体同时成为合法候选，语言决定应选哪个。测模板、typed pointer、直接复制和原生调用；引入可交换或等价来源为正例。最强竞争是 NESTFUL 的显式引用与 ToolSandbox 的来源依赖匹配。
3. **验证度量的适用范围。** 在可替代执行与合法特化存在时，以独立状态及请求约定判分；冻结可重绑程序后才可提出跨世界等价主张。该项当前首先服务前两项的评测设计，泛化为 verifier 工具的独立价值还需公开误判样本。

最终投资排序须结合本轮实验、公开任务的自然出现频率和简单基线。上述三个命题均为待检验研究选择。

## 第三轮查新的两项修正

另一个近同名工作 SOPBench（Li 等，EMNLP 2026）已在七个领域的 830 个测试例中组合 Single、And、Or 与 Chain 约束。其公式将多个二元核验结果通过规则函数组合为服务可执行条件。作者分别验证终态、动作许可与先行查询覆盖。公开代码还将当前工具参数映射至已有调用，并计入若干动作本身隐含的依赖。将布尔条件映射到语言、验证辅助查询、识别合规先后次序都已有直接先例。需要进一步检验的是，当业务流程许可多种做法时，用户当次表达能否改变必查或可省的部分；该问题还需要观察这种表达真实出现的条件。[正式论文 §3.2–3.4、表 1](https://aclanthology.org/2026.emnlp-main.936/) · [固定版本源码](https://github.com/Leezekun/SOPBench/blob/8790ed7406acbd22270f90bd1c4038de3fc5db8f/env/evaluator.py#L272)

本轮也静态核验了 Amazon KDD SOP-Bench 仓库中的两个流程。订单模块输出单个决策标签，要求四个工具全部调用，同时运费的实际值只影响部分完整工具返回的附加字段。30 行订单中有两条因同一客户被标记而直接确定为拒绝，仍有四步办理的义务。客服模块则明确允许确认区域故障后结束后续诊断，并要求继续记录与结案。这些是公开流程对不同动作义务的实证例子；跨流程差异保留了政策、客户目的和输出格式等混杂。它们不能代替同任务的措辞消融，也不能说明用户的额外要求是否普遍或模型是否经常忽略。方法与逐项核对见[离线审计](EXPERIMENTS/sop_workflows/README.md)和[机器可读结果](EXPERIMENTS/sop_workflows/results.json)。

本轮公开语料与真实工具 pilot 缩小了可支持的主张。HotpotQA 的 24 条 no/both 分层样本中，有 21 条是同一谓词的合取。6 条有可辩护的单来源反证，进一步收紧类型假设后仅余 3 条。原任务还评分支持事实。在封闭字段的 8 个主试验中，GLM 的终答与充分证据均达 8/8，最小充分查询为 7/8。所有主试验的正确标签都是 FAIL，固定输出 FAIL 的策略也达到 8/8 终答正确，只有 2/8 取得所需证据。这里最可靠的结果是三种计分能够区分，而模型存在普遍提前停止困难仍缺乏证据。[自然语料复核](EXPERIMENTS/conditional_reads/CORPUS.md) · [预登记设计](EXPERIMENTS/conditional_reads/PROTOCOL.md) · [模型与确定性对照](EXPERIMENTS/conditional_reads/analysis.json)

绑定实验也要求收紧“同型候选需要推理”的表述。将两个公开数据版本按表达式图、参数角色和数值唯一对齐，得到 72 对；其中 38 对采用不同的合法生产顺序。已知正确消费工具及槽时，按出现顺序分配两个操作数可在 NESTFUL 的这 72 题全部命中。局部强模型探针在原序和合法换序分别有 7/8 返回正确原生调用，另有接口或协议失败。这些样本适合校准顺序捷径与评分器，尚不足以支撑跨工具实体绑定器的必要性。[组内匹配与假设](EXPERIMENTS/binding/REPORT.md) · [小样本模型统计](EXPERIMENTS/binding/model_summary.json)
