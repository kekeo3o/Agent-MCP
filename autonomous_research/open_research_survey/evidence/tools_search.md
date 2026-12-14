# 工具发现、组合与规划的检索及二次反驳

检索截至 2026 年 12 月 10 日（上海）。本分支从上一轮在 NESTFUL 中观察到的顺序变化，以及 Information Fidelity 独立验证的 NO-GO 出发，重新检索论文。没有将旧实验或同题的多次执行计作新论文证据。23 项进入索引，7 项进入正文深读。其中 T07 只按 Workshop 计，T12 的正式版为 Industry Track，T15 的会议接收与公开正文版本分别记录。所有数字均为原论文结果。

## 检索经过

| 轮次 | 实际使用的关键词组合（英文） | 追查或排除的对象 |
|---|---|---|
| 发现与训练 | `tool retrieval compositional discovery`、`multi-step tool retrieval via query planning`、`tool retrieval planning single multi-tool` | 从 ToolRet、ToolQP 到 Plan or Retrieve First，继续追到任务级完整率、端到端执行及检索成本的区别。 |
| 多步状态与协议 | `dynamic tool environment schema evolution API updates`、`schema hypergraph tool planning`、`MCP benchmark live effect-scored` | 将工具列表变化、初态变化与一次工具结果改变后续选择分开；按作者仓库或会议记录区分公开评测协议。 |
| 反馈时机与执行 | `planning horizon data-centric tool calling`、`execute separately adopt selectively`、`speculative parallel tool calling side effects`、`tool graph Q-function` | 检查是否已有人直接比较长短计划、隔离分支、加入额外 scorer、可逆并发。 |
| 二次查新 | `alternative valid tool sets equivalent combinations`、`tool retrieval annotation expansion`、`version-conditioned executable support`、`contingent planning successful tool response`、`evidence-guided recovery ambiguous outcomes` | 检查“组合不唯一”“有状态图”和“失败后重试”的提议是否已被正面实验覆盖。 |
| 跨领域反驳 | `source dependence restated evidence agents`、`negative evidence empty search result closure scope`、`query-relative completeness negative target search`、`exhaustive broad info seeking agent benchmark` | 从 MCP 溯源查到 EMNLP 多源相依、PVLDB 查询完备性、ClosureBench、WideSearch 及一项公开 GUI 研究提案，以决定是否淘汰看似新的想法。 |

先用网络检索扩展词表，再核对 ACL Anthology、PMLR、ACM DOI、ICLR、NeurIPS 海报页、Workshop 接收名单和 arXiv。论文原始落地页提供作者及标题。T14 的 NeurIPS 官网通过普通 HTTP 客户端取回并核对题名，T15 通过主办方日程逐字查到题名与作者。对只有 arXiv 记录且未核实正式发表的条目，保留其公开版本身份。此过程属于围绕选题的滚雪球检索，无去偏意义上的全库召回率。[T14 官方海报](https://neurips.cc/virtual/2026/poster/139650) · [T15 主办方日程](https://ngen-ai.org/program.php) · [T07 Workshop 接收名单](https://ptaworkshop.github.io/accepted-papers.html)

## 七篇正文的复核位置

对以下原文实际下载并提取页面，重点查看正文方法、对照实验和限制。T02 的 ACL 版 PDF 在本机提取时仅得到页码，因此本地用作者版读取正文，并在正式版网页 PDF 的可检索文本上复核表 3 等结果。会议正式稿与作者版可能存在编排差异。归档仅记录来源和摘要，未提交论文 PDF。原地址若产生新版本，可用 SHA-256 检测变化。

| 项 | 实读材料与页数 | 本次下载的 SHA-256 |
|---|---|---|
| T01 | [arXiv 作者版，37 页](https://arxiv.org/pdf/2605.10787) | `df3f3c70175ba5d0e78e4d6ac16dfa01916acf7041a12e2c9729698bac9330da` |
| T02 | [ACL 正式版，26 页](https://aclanthology.org/2026.findings-acl.2090.pdf)；[作者版，25 页](https://arxiv.org/pdf/2601.07782) | `be69517b2f0044e32c6f8122977138cb7720427c805de6e4251a0afca8f10fd7` / `afed5d84eb30666ec54c65ed9886551692282c1389efd5c6709b3f92cdb74b38` |
| T03 | [预印本，17 页](https://arxiv.org/pdf/2610.41905) | `2662dd6bf676523e0b09eaed82251f987184f9386663bd519e2906fb6222756e` |
| T04 | [CAIS 作者版，29 页](https://arxiv.org/pdf/2605.08477) | `36ba313482df17e1f72ad5fd099e14fd3686e538c9b459f461d3c4640b7502f3` |
| T05 | [预印本，15 页](https://arxiv.org/pdf/2610.22688) | `9006ad5ce75d6e279cc3379a2977c3a4f155e967d71526f62a3779915adfb0fb` |
| T06 | [ICLR 作者版，25 页](https://arxiv.org/pdf/2510.04371) | `022eb41fc79c9bbc9e2cb89ac882be706778328090bee13f4fd2add778974911` |
| T07 | [Workshop 作者版，14 页](https://arxiv.org/pdf/2611.20569) | `0cdd5506474dffc2a66f8342382c508333c3b8de92a5991dc2875a77d30f5c75` |

## 哪些想法改变了优先级

**替代工具能否让参考集评测失效，只能按场景问。** ToolEX 在 7,360 个 Tool-DE 查询上得到 67.9% 的子查询有语义替代工具，平均每题有 5.3 个替代组合。正文 §3 的候选组合主要经模型检查能力与依赖。作者另在 568 个 ToolBench 任务上做替换后端到端评测，图 6 的六种指令类型均相对原参考组合提高通过率。单个组合是否真的保持相同效果仍可能判错，也是作者明确的限制。T03 的 AppWorld 专家参数来源和实际 60 题运行则说明参考集缺项经常导致真的失败。两项研究的单位分别是子查询、工具参数和整题，不能比较百分数来判断谁对。泛化的“多参考替代标签”应淘汰，运行时再验一次也是 ToolEX 明确提出的后续工作。[ToolEX §3、5 与图 6](https://arxiv.org/html/2609.08327) · [T03 §5.3–5.5](https://arxiv.org/pdf/2610.41905)

**可保留一项低成本的先验检验。** 寻找来自真实公开 API 的同一对工具、同一客户目标，在已有记录覆盖区间、对象标识或允许附带修改改变时，两条替代路径的终态等价性自然翻转。先做盲评和确定性运行，和 ToolEX 语义判断、参数类型检查、仅执行一次三种廉价基线比较。若只有措辞等价、偶发异常或单个手造 API，而没有跨状态翻转，停止。即便翻转真实，也须显示它改变了路由选择、排名评价或用户交付，方能形成实证贡献。版本与依赖维护已有强近邻，T13 的重新发现与增量缓存，在 24 项更新任务上 Qwen 完成为 19/24 与 18/24，Llama 均为 6/24，昂贵方法没有跨模型稳定优势。[版本条件支持](https://arxiv.org/abs/2612.01375) · [HyperAgent](https://arxiv.org/abs/2608.02650) · [反事实选择训练 MagicSelector](https://arxiv.org/abs/2607.17751)

**“遇到异常就重规划”已覆盖。** ToolMaze 的难例已经交叉显性/隐性与瞬时/永久扰动，AdaPlanBench 已研究世界和用户约束逐步揭示；Evidence-Guided Recovery 已研究未能确认写操作是否完成时的状态和证据。这些工作与 T04 的查询失败时重规划共同构成必要对照。只能问一个可分辨的问题，例如同一正常、可解析、非空返回是否应改变原计划，以及无须改变时过度重规划的代价。若简单业务分支或已有约束检查能全部判定，只适合工程规则。[ToolMaze](https://arxiv.org/abs/2606.05806) · [AdaPlanBench](https://arxiv.org/abs/2606.05622) · [Evidence-Guided Recovery](https://arxiv.org/abs/2610.41453)

**“多家工具一致便算佐证”的直接近邻足以取消宽泛立项。** Evidence Laundering 已用相关来源检验深度研究 Agent 的错判，Copies or Sources? 研究多 Agent 重述同一观测，ProvenanceGuard 则专门研究 MCP 多源事实被错误归给其他来源。将来源去重或计算上游独立性直接用于 MCP，不足以支持新颖性。[EMNLP 2026 正式论文](https://aclanthology.org/2026.emnlp-main.509/) · [Copies or Sources?](https://arxiv.org/abs/2610.06192) · [ProvenanceGuard](https://arxiv.org/abs/2606.18037)

**“空结果能否证明没有”已有明确题目和方法提案。** ClosureBench 有 960 个实例，区分开放、封闭与局部封闭世界，还包括行动、来源范围与更新。其不同模型在核心判断应切换的情形中准确率从 18.23% 到 99.31%，强系统天花板是具体反例。PVLDB 2011 已形式化局部表完备性何时蕴含查询答案完备性。2026 年 10 月公开的 GUI 研究提案进一步给出按查询、作用域和快照判断负向搜索的覆盖回执；该提案注明没有实验。WideSearch 和 DeepSearchQA 已直接评估广泛搜索和结果完整性。[ClosureBench](https://arxiv.org/abs/2611.26335) · [PVLDB 原文](https://www.vldb.org/pvldb/vol4/p749-razniewski.pdf) · [公开 GUI 提案](https://github.com/Unjuno/agent-interface/issues/5865) · [WideSearch](https://arxiv.org/abs/2508.07999) · [DeepSearchQA](https://storage.googleapis.com/deepmind-media/DeepSearchQA/DeepSearchQA_benchmark_paper.pdf)

**若仍有兴趣，先测能否区分行动价值。** 用户问一个符合条件的记录，拿到首个匹配便可能足够；用户问是否所有记录都符合，或是否没有匹配，同一页的结论可能需要不同范围。先取两个公开、可复位服务的真实枚举契约和自然任务，将已声明完备、可花一次调用查明、固有不可知三种情况分开，统计误判全无与过度保守。基线包括明确给 ClosureBench 式契约、机械消费游标到尽头、读 schema 的确定性规则。若公开任务稀少、答案只取决于 has_more，或强模型/规则已经全解，则撤回。这是一种可否决的测量候选，不主张新的数据库原理或通用防御。[ClosureBench](https://arxiv.org/abs/2611.26335) · [现有公开提案](https://github.com/Unjuno/agent-interface/issues/5865)

**可撤回的另一种解释。** T07 的类型图输给同图 PageRank，加入可读具体状态的 LLM scorer 后领先，但缺少等额 no-graph scorer，且论文没有开放实验图、代码或轨迹。在可公开基准上先比较“同一个评分器、同样候选、同样 token、真实边/重排边/无边”。这能检验看似多步图推理的效果是否实际来自额外评审预算。只复现一个未做消融适合作为短期实证对照，不能直接充当完整研究主线。[T07 §4–5](https://arxiv.org/pdf/2611.20569)
