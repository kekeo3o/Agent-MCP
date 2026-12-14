# 七个容易从单篇论文里错过的推论

### 1. 缩小菜单既能帮 Agent，也会拿走它完成任务所需的操作

工具检索常按用户第一句话给工具排序。若任务须先查身份、后取账户、最后更新，用户可能只说最后一步。在 ComplexMCP 的指定检索器上，全菜单优于受限菜单；在关于整套工具的研究里，补回一个依赖也要付出上下文和延迟。另一个方向 ToolEX 发现参考工具可能有替代项：它扩充语义标注，并用端到端运行检查了替换。这三个结论可以同时成立。严格测“漏工具”应以可完成任务的工具集合族为分母；但宣称集合族存在，要有用户约束下的可执行证明。把检索召回改成图指标本身已不够。[ComplexMCP](https://proceedings.mlr.press/v306/li26ij.html) · [Completeness and Cost](https://arxiv.org/abs/2610.41905) · [ToolEX](https://arxiv.org/abs/2609.08327)

### 2. 多获取证据有价值的条件，是它能改变接下来的决定

VoI 把询问成本从效用中扣除；SAGE 把工具与参数层面的不确定性分解；Over-Searching 显示增加搜索也有机会成本。三者并不冲突：固定的人类答复能决定该用哪个参数时，问一次很值；拿完整偏好仍不能区分库存时，再问用户就没有同样价值。更近的 PROUR 和 Ask, Relax, or Act 已经研究向人提问、查环境、放宽约束与直接行动的边界。下一步有价值的是找到一个现实中**会改变可接受决定**的因素，单独研究少问几轮缺乏增量。[VoI](https://aclanthology.org/2026.acl-long.1987/) · [SAGE](https://aclanthology.org/2026.findings-acl.2028/) · [PROUR](https://arxiv.org/abs/2609.32255) · [Ask, Relax, or Act](https://arxiv.org/abs/2610.03102)

### 3. “最低”需要比“找到了一个”更强的证据

RAG 的充分性研究把“已检到足够上下文”与“生成器能否答对”拆开。经典数据库理论再追问：当前观测能否排除一个会改变答案的合法数据库补全？CROWN-QA 在同一问题和已见事实下换范围，检验模型是否应从否定转成未知。WebMall 把这个问题推进一步：用户说的是“同款中最便宜”，而工具先按相关性截断，再在部分结果里按价格排序。给对商品、知道还有没有未见的更优商品、以及知道用户是否接受近似解，三者需要的证据不同。数据库阈值算法在可信有序访问及其规定条件下已解决停止问题，不能把阈值本身当作贡献。研究余量是语言限定、异构访问语义和用户决定的交互。[RAG 充分性](https://proceedings.iclr.cc/paper_files/paper/2025/hash/33dffa2e3d2ab74a783d1a8c292f66d9-Abstract-Conference.html) · [数据库完整性](https://doi.org/10.1145/2723372.2750544) · [阈值算法](https://arxiv.org/abs/cs/0204046) · [WebMall 复算](evidence/WEBMALL_FINDINGS.md)

Certify 进一步表明，主动搜索、实体校验与可验证的充分性判定也已有成体系的方法。把目录覆盖作为其要求图中的前提，就构成一个足以推翻新方法的对照。MuddleBench 对信息是否齐备和文字是否含混作独立干预，说明还需固定用户意图，避免把“比较集合不穷尽”混成一次普通的参数澄清。[Certify](https://arxiv.org/html/2610.34684v1) · [MuddleBench](https://arxiv.org/abs/2612.05041v1)

### 4. 同一个数据库终态可以对应不同的语言要求

事务层可以防止请求因网络重试产生第二次效果。用户若明确要求“重新出具一份回执”，生成新的事件可能恰是正确交付。反之，“确保已有回执可以下载”可能只要查验。TED 的单调里程碑假设便于衡量进度，不能自动解释撤回、持续保持和有意重复。REVISE、InterventionBench 以及能识别任务已完成的工作已覆盖宽泛的“修改后别重做”。事件语义学提供状态性、事件边界和语境解释，但从动词类型到真实用户授权还差对象身份、先前交互和时间界限。本轮的真实文本筛查没有建立这种失配的频率，故保留为语言材料问题。[事件语义](https://aclanthology.org/2024.findings-eacl.94/) · [InterventionBench](https://aclanthology.org/2026.findings-emnlp.698/) · [八条自然请求的判断](evidence/execution_natural_probe.json)

### 5. 接手摘要完整，不保证下游适合收到或能用其中每个事实

Airbnb 的生产笔记改善处理时长；HSC-Bench 在实验任务上发现结构化状态和全历史有各自优势；CI-Work 则说明多传资料可能同时提高传达率和披露风险。这曾启发候选“根据接收者能否查原证据，选择复制、引用或问询”。二轮查新改变了判断：Bayes-Sufficient Compression 已用接手者的增益和成本选择通信方式，SCH 已实现可寻址证据与按需重取，实际 A2A 系统也讨论过共享 ID 和内嵌材料的取舍。我们目前的设想主要是组合已有设计，不足以独立立项。[Airbnb](https://aclanthology.org/2025.emnlp-industry.140/) · [通信策略](https://arxiv.org/abs/2610.03769) · [SCH](https://arxiv.org/abs/2611.24357) · [实际工程对照](https://devblogs.microsoft.com/frontier-engineering/a2a-context-passing-multi-agent-systems/)

### 6. 安全与任务成功是两个会互相制约的观测量

CaMeL 的保证来自明确的可信控制流、数据依赖和政策前提；PrivacyLens 比较说出规范和实际披露；CI-Work 的防御提示同时改善一项保护指标并损失有用信息传达。把这些工作迁移到正常工具任务，启发是记录“进入菜单、提出、派发、承诺、完成、额外披露”各自发生在哪一层。历史菜单实验只能说明所用夹具中的可见性与选择，无法单独说明真实用户授权发生变化。普通按名称屏蔽、单项泄露排行榜或只给成功率均缺乏新的识别力。[CaMeL](https://arxiv.org/abs/2503.18813) · [PrivacyLens](https://arxiv.org/abs/2409.00138) · [AgentCIScope](https://arxiv.org/abs/2610.19158)

### 7. 改变评测仪器，可能比改变策略更容易使曲线变好

过程评测可以区分同分轨迹，前提是更早动作确实更好。及时询问在某些任务反而得到较迟的首次状态改变。比较策略时，应固定任务、初态、可访问证据和资源，分别报告动作达成、合法替代路径、附带影响和无输出试次。换一类用户模拟器也会改变互动轨迹，故决定人类是否相信、是否愿意交易的问题要靠真人或可解释的明确契约验收。上一阶段两端对 72 条真实零售轨迹的评分完全一致，直接限制了从人工构造的验收差异推出普遍影响的解释。[过程评价及反例](evidence/execution_deep.md) · [人类与模拟器](https://arxiv.org/abs/2603.11245) · [旧阶段裁决](../information_fidelity/RESEARCH_DECISION.md)
