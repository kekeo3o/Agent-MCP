# 现有研究已经解释了什么

核对日期为 2026-12-10。文献里已有三条直接相关的证据链：原题会泄露解法，评分器会接受不合意的交付，跨宿主移植需要检查 parity。研究空间取决于能否在**同一发布任务的一对可运行端点**上，找到新的、自然发生的调查要求差异，以及这种差异对模型比较的实际影响。原文版本、获取结果和本地散列列于[来源清单](literature/references.json)。

## 泄露、必要提示与任务信息不足

**SWE-Bench+。** 早期预印本和 AIware 2026 会议版本实验范围不同。会议版研究了三个 Agent 共同解出的 217 个 issue 和 651 份补丁，区分题面泄露与弱测试，分别使用 SoluLeakDetector 和 TestEnhancer。以共同解出的题为条件，作者报告 60.83% 含解法泄露；这个选择会富集容易解决的题，不能用作 MCP 任务的先验发生率。题面已有答案成分这个现象本身已经被直接研究。本轮下载作者的 Zenodo 整包，检视程序、README 与代码路径，明确找到了 test_enhancer。按检测器专名和常见命名检索可读源文件未定位到可直接运行的 SoluLeakDetector 入口；没有把增强测试的程序当作泄露检测器。会议 PDF 的本地直连失败，另以会议发布页、公开论文和归档互核。[会议记录](https://2026.aiwareconf.org/details/aiware-2026-benchmark---dataset-track/3/SWE-Bench-Enhanced-LLM-Coding-Benchmark) · [早期 v2](https://arxiv.org/html/2410.06992v2) · [官方归档](https://zenodo.org/records/18005835)

**Between Spoilers and Guesswork。** 论文区分缺少关键信息与给出过多解题细节，研究依据 gold/test 依赖选择规格提示，再比较不同提示粒度。直接出现实现文件名有时属于作者刻意提供的接口约束，需结合调用处、测试真正检查的条件和其他合法解判读。本轮在作者发布的 PyGMT 4463 上运行官方 DefUse、communication/All 与 Declaration，并和作者发布的提示逐项核对。Declaration 是 37 字符，Pro 是 745 字符。普通标识符交集为空，工具仍按新增 Python 文件的保留规则给出路径；测试通过顶层公开接口调用。程序能证明哪段提示被暴露，不能单凭这个例子证明内部文件名对任何正确实现都是必需。这个有意的提示策略属于 G。[论文 v1](https://arxiv.org/html/2610.22760v1) · [固定实现](https://github.com/IBM/swe-hints/tree/6347ab8ff346689c849e7574902c0c6286f5822c) · [本地官方运行](literature/ibm_control/REPORT.md)

## 通用审计和轨迹审计

**BenchGuard。** COLM 2026 定稿使用结构化协议联合核查说明、输入、评测程序、参考实现等材料，可追加轨迹。作者报告 ScienceAgentBench 有 12 个作者确认的问题，在 BIXBench Verified-50 上与专家问题精确匹配 83.3%。其 instruction 协议已有条件发现任务缺参数、输入缺说明或内部要求互相矛盾。仅给移植版本时，方法还能发现不自洽之处；要判定“原本需要调查的某项事实变成了公开提示”，还需要原端点提供历史对照。本研究实际执行固定提交的官方 Python instruction 协议及解析器，注入 PCL 传输、提供本地 scorer 源码，不提供完整参考实现，也没有复跑作者五模型全套协议。不能用单协议的格式失败推断完整 BenchGuard 无效。[论文 v2](https://arxiv.org/html/2604.24955v2) · [官方仓库](https://github.com/XinmingTu/BenchGuard) · [接入代码](baselines/published.py) · [实测比较](BASELINE_COMPARISON.md)

**Auto Benchmark Audit（ABA）。** 作者对 168 个基准做任务级审计，借助任务资产和轨迹识别歧义、环境依赖和评分错误，并用专家复核、已合入修订和下游分数变化支持解释。论文在 SWE-bench Verified 与 Terminal-Bench 2 的筛选实验中已报告模型排名或成绩变化。仅发布一批同类型问题或证明“评测实现能影响排名”，创新空间很小。它的任务选择、判断目标和检索上下文不同于本实验的跨端点 C/D；新增参考端点和世界重放可以作为它的证据输入。本轮检查了论文、发布实现与执行入口，把有限模型调用集中给能在同一材料上比较的 BenchGuard 协议，没有运行 ABA 全套审计，也没有引述其总检出率作为本研究的基线成绩。[论文 v2](https://arxiv.org/html/2605.26079v2) · [官方实现](https://github.com/IsThatYou/auto-bench-audit/tree/ba249e4376c0bcdda8ebe60597df7bccee5b7cc5)

**Automated Transcript Analysis。** 作者为四类异常制定可人工评分的规则，包括接触标准答案、工具故障、可猜测性和答案格式歧义；在独立 Inspect Evals 测试集比较自动扫描器与人工标注。模型和基准改变时，检测性能也会变动。轨迹非常适合查明 Agent 有没有读到某个值或有没有遇到工具错误；只观察一条对话无法证明未访问的其他工具都不可能提供必要输入。本轮保留每份真实轨迹，并以同一行为双评分和真实环境反事实补这两种缺口；未为自定义轨迹重新标注该文的四类人工金标，未给出对作者扫描器的优越性结论。[论文与附录](https://arxiv.org/html/2607.27518v1) · [官方评分和扫描资源](https://github.com/Generality-Labs/scanner_evaluation)

## 跨框架 parity、验收变更与修订

**Harbor Adapters and Harbor-Index。** v3 的附录 D.3–D.4 写明适配时先重建任务与 oracle，再审阅输入、执行配置、工具和代理。常用 parity 为相同 Agent 和模型，每侧默认运行三次，比较均值和标准误。原版没有兼容 Agent 时，允许在源仓 fork 中对称增加 CLI；因此必须注明实际匹配的源端。均值相近本身不能识别同分但调查路径或要求改变；规范中的源码审阅和配置对齐可能发现这种问题。我们复现的 SpreadsheetBench 正体现两者的区别：补充端点的实际题文和工作簿相同，却接收不同文件名。没有自然计分受损证据。[Harbor v3 附录 D](https://arxiv.org/html/2609.04298v3#A4) · [具体任务的维护者说明](https://github.com/harbor-framework/adapters/blob/1e2b71eabe9c9edd811835b9e2a821dbf29e6fb6/src/spreadsheetbench-verified/README.md) · [实测](exp1_harbor/REPORT.md)

**Establishing Best Practices for Building Rigorous Agentic Benchmarks。** ABC 的检查项覆盖目标与评测方式是否相符、无效或平凡策略、评测工件和结果报告，已有具体基准的人工审计。将这些问题逐项填成检查表能提示“谁看到什么”和“为什么空操作能通过”；对所有允许通道逐一给出双世界见证，才可进一步限定一条缺失结论。本轮 τ² Retail 的 no-op 有一题两侧都接受，该现象值得随分母报告，但不能作为由移植引入的异常。[论文 v5 与附录](https://arxiv.org/html/2507.02825v5) · [项目](https://github.com/uiuc-kang-lab/agentic-benchmarks) · [双侧重放](exp1_inspect/REPORT.md)

**When Agent Evaluation Becomes Unreliable。** v3 明确引述上游已有报告，使用状态不变量、对照与故障注入验证 oracle 的完整性，还报告跨基准迁移失败。预印本报告的结果包括在 4,320 次评测上重新计分，以及 54/57 个可区分变体被检出。本文没有复现这两个数字。本轮重放同一数据库和对话、只改结束事件的做法与这类测试高度重叠。两个家族各有一个 F 见证，达不到该工作的自然影响证据强度。[论文 v3 第 3–4 节](https://arxiv.org/html/2610.16067v3)

**实际维护记录。** Terminal-Bench 2.1 对 2.0 的 89 题中 28 题作修订，逐题 PR 与新旧得分均已公开。τ³ 维护者报告修复了 27 道 airline 和 26 道 retail 任务，包含错误期望动作、缺失回退和不可能的约束，许多来自 SABER 的 τ-Bench Verified。它们提供高于静态差分的外部证据和维护者判断。这些是显式新版本；本轮冻结的 τ² test 与 Inspect Evals 针对同一数据版本，不能把官方跨版本修订记成其自然缺陷。[Terminal-Bench 公告](https://www.tbench.ai/news/terminal-bench-2-1) · [逐题 PR](https://github.com/harbor-framework/terminal-bench-2/pull/53) · [τ³ 公告](https://taubench.com/blog/tau3-task-fixes.html) · [SABER](https://arxiv.org/abs/2512.07850)

**反事实的先例。** Contrast Sets 通过改变一个能决定答案的因素并相应修改标签，检验模型的局部行为。EXP5 将变动放在可观测的模拟环境里，保存不变的首轮请求、变化的工具回执和交叉验收矩阵。这能区分题面给出答案与通过工具得到答案两种充分条件；通过反事实评测能力本身已有明确先例。[Gardner 等，EMNLP Findings 2020](https://aclanthology.org/2020.findings-emnlp.117/) · [本轮世界重放](COUNTERFACTUAL_STUDY.md)

## 对贡献边界的判断

若目标只是标出泄露风险或标签歧义，已有规则、公开审计器和人工复核覆盖了实质问题。若目标是证明两个任务版本仍要求同一种调查能力，则要知道源端哪一角色收到什么、对照允许哪些替代交付，并有自然版本间的可执行差别。分数 parity 不能单独证明这一命题，成对审计也不能单凭文本证明所有工具路径都缺失信息。本轮提供的增量是可复查的两端验收差异、同首请求的世界干预和有限世界最小充分通道实现。新样本未证实自然 C/D 能跨维护者复现，现有数据也不足以说明这种增量能比公开方法多发现具有自然评分影响的缺陷。[逐题审计](DATASET_AUDIT.md) · [方法边界](METHOD_EXPLORATION.md) · [选题裁决](RESEARCH_DECISION.md)
