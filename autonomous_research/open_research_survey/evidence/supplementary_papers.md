# 主索引之外用于反驳候选的 21 篇论文

本表回答另一个问题：在初筛和深读之后，哪些补查材料改变了候选判断？以 2026 年 12 月 10 日的四支检索记录为范围，将 arXiv 版本、论文集页面、方法别名和 PDF 对齐到作品的规范题名，再与 104 篇主索引逐项去重。以下 21 篇只作补充索引，均未追加计作 28 篇深读。厂商博客、GitHub 议题及数据更新日志单列为工程或资料证据，不算作论文。表内“预印本”表示本次核实了该版本公开且作者可辨，尚未取得独立的正式论文集证据；它不代表已确认稿件没有在其他地点发表。[主索引机器记录](corpus.json) · [工具检索](tools_search.md) · [交互检索](interaction_search.md) · [执行检索](execution_search.md) · [范围复查](scope_search.md)

## 工具发现、失效后恢复与证据来源

| 规范题名 | 作者、年份与核实状态 | 对候选的反证及出处 |
|---|---|---|
| MagicSelector: Joint Optimization for Agent Tool Selection via Counterfactual Decomposition and Progressive Reranking | HONOR Agentic Search Team，Zhengzong Chen 等，2026；预印本 | 已组合反事实任务分解、渐进重排与动态 Top-K。只在新框架里重训工具排序器并不能建立用户条件会让同一工具对的可替代性翻转。[原文](https://arxiv.org/abs/2607.17751) |
| When Tools Fail: Benchmarking Dynamic Replanning and Anomaly Recovery in LLM Agents | Dongsheng Zhu 等，2026；预印本 | **ToolMaze** 是此文的基准名。它以不同拓扑、故障和可选路径测试是否能重规划；发现环境变化后重新选择工具已有直接比较。[原文](https://arxiv.org/abs/2606.05806) |
| AdaPlanBench: Evaluating Adaptive Planning in Large Language Model Agents under World and User Constraints | Jiayu Liu 等，2026；COLM 2026 官方录用名单 | 环境或用户约束在计划违反它们时逐步披露。由新反馈决定修订行动已被独立测过。但违反后才揭示约束的设置不足以决定一般情况下应先问人还是查工具。[原文](https://arxiv.org/abs/2606.05622) · [COLM 录用名单](https://colm.eventhosts.cc/Conferences/2026/AcceptedPapers) |
| Evidence-Guided Recovery for AI Agents with Ambiguous Tool Outcomes and Partial Execution | Genliang Zhu 等，2026；预印本 | 区分失败、已提交或仍在执行的工具动作，结合剩余义务、可用验证手段和终态证据。简单提出“遇到模糊回执应查再重试”缺独立新意。[原文](https://arxiv.org/abs/2610.41453) |
| Evidence Laundering: Deep Research Agents Mistake Correlated Sources for Independent Evidence | Ruihua Zhou 等，2026；EMNLP 2026 主会 | 已在深度研究任务中测试把相关来源误当成独立证据。若候选只计算返回了同一结论的工具数，就混入了论文所揭示的效应。[正式论文与出版记录](https://aclanthology.org/2026.emnlp-main.509/) |
| Copies or Sources? Measuring How LLM Aggregators Count Restated Evidence in Multi-Agent Systems | Jianxin Gao 等，2026；预印本 | 固定底层观察，改变同一观察被转发和复述的次数，再从汇总信念推断复述被当成多少份额外证据。把消息去重作为贡献会与它直接重叠。[原文](https://arxiv.org/abs/2610.06192) |
| ProvenanceGuard: Source-Aware Factuality Verification for MCP-Based LLM Agents | Ander Alvarez 等，2026；预印本 | 在 MCP 回执中保留工具、来源和原始返回，对回答的原子命题逐项核查来源。用 MCP 轨迹识别引错来源已经有成型方法。[原文](https://arxiv.org/abs/2606.18037) |

## 澄清、交接及错误状态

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

## 比较域、目标持续性与跨域先例

| 规范题名 | 作者、年份与核实状态 | 对候选的反证及出处 |
|---|---|---|
| Completeness of Queries over Incomplete Databases | Simon Razniewski、Werner Nutt，2011；Proceedings of the VLDB Endowment 4(11) | 从已知完整的表范围判断某项查询能否返还完整答案。查询相对完整性已有形式理论，本轮主库的 2015 年 SIGMOD 工作是另一篇作品。[PVLDB 原文](https://www.vldb.org/pvldb/vol4/p749-razniewski.pdf) |
| DeepSearchQA: Bridging the Comprehensiveness Gap for Deep Research Agents | Nikita Gupta 等，作者报告标为 2025-12-11，arXiv 于 2026-01-28 发布；已核到技术报告和预印本 | 对多个领域的搜索任务评判是否给出完整答案集合，也记录过早停止和用过多低置信项换取高召回。仅为“代理广泛搜索”加覆盖评价不能独立立题。[原始报告](https://storage.googleapis.com/deepmind-media/DeepSearchQA/DeepSearchQA_benchmark_paper.pdf) · [arXiv 版本记录](https://arxiv.org/abs/2601.20975) |
| BDI Agent Architectures: A Survey | Lavindra de Silva、Felipe Meneguzzi、Brian Logan，2020；IJCAI 2020 Survey Track | 综述信念、愿望、意图以及目标类型。区分实现目标与维护目标有长期代理规划背景，不能仅靠换成自然语言或 MCP 重新主张这一分类。[IJCAI 正式论文](https://ijcai.org/proceedings/2020/684) |
| The Different Readings of Wieder ‘Again’: A Structural Account | Arnim von Stechow，1996；Journal of Semantics 13(2) | 事件再次发生与恢复某状态的读法已有专门语言学研究。新事件是否为用户预期交付，仍需真实动作语境及可区分的验收条件。[正式论文](https://doi.org/10.1093/jos/13.2.87) · [原刊目录](https://academic.oup.com/jos/issue/13/2) |
| ProductWebBench: Evaluating Website Continuity Beyond Task Completion | Jiajun Wu 等，2026；预印本 | 在真实前端仓库的分阶段修改中，同时检查新需求及先前功能是否仍然有效。以“达到后又退化”替换单调里程碑已有可执行近邻。[原文](https://arxiv.org/abs/2610.31118) |
| EComAgentBench: Benchmarking Shopping Agents on Long-Horizon Tasks with Distributed Hidden Intent | Zeyao Du、Tong Li、Haibo Zhang，2026；EMNLP 2026 Industry Track | 将隐含购物意图分布在用户查询、可查档案与澄清答复中，核对最后商品是否符合条件。购物场景下主动发现用户需要什么已有直接工作；货源比较域是否完备须另作辨识。[原文](https://arxiv.org/abs/2606.17698) · [正式论文与出版记录](https://aclanthology.org/2026.emnlp-industry.61/) |

去重时，版本条件工具发现已归 T13，HyperAgent 归 T16，Morae、WebLINX 分别归 I17、I20，MuddleBench 归 I16，Certify 归 D28。DynaRev 的交互和执行分支记录同样只算一篇。一个课题在多个检索分支反复出现，意味着它能从不同方向限制候选主张，不会增加独立文献数量。[主索引与分支对应](corpus.json)
