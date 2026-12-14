# 信息范围、接手与披露的复查入口

截至 2026 年 12 月 10 日（上海），本分支保留 D01–D29 共 29 条不同题名，七篇有问题形成、关键实验和失效边界的逐篇读解，另外 22 篇记为定向核查。范围包括工具返回是否支持某种结论、别人能否继续已有工作、特定角色能收到什么信息，以及代理用户能否代表真人。相同论文也可能出现在执行或交互清单，全调查计数需按题名或 DOI 去重。[文献行与正式状态](scope_catalog.jsonl) · [七篇读解](scope_deep.md) · [其他三支的检索记录](tools_search.md)、[交互](interaction_search.md)、[执行](execution_search.md)

## 可复核的材料与选择标准

1. 每个 D 编号均指向 arXiv 标识、发表状态依据和纳入原因。正文保存为固定版本的 HTML，另存检索时的摘要页。此次用 Python 标准库重算，29/29 摘要页和 29/29 正文的 SHA-256 均与清单一致；缓存中有完整文件，不表示研究者精读了其中每篇。D03、D05、D06、D07、D08、D11、D28 分别覆盖企业披露、跨 Agent 接手、生产客服笔记、闭合推理、范围夸大、跨站检索接口及按要求主动搜索的充分性判定。[来源配置](scope_sources.json) · [版本、散列和章节列表](scope_reading_sources.json) · [收集程序](collect_primary.py)
2. 发表身份以当时可核查的正式论文集、会议网页或 DOI 为依据。若只有预印本、录用清单或日程，按相应层级记录；正文技术报告与会议短文分开。清单的 `year` 取 arXiv 首稿年时可以早于 `status` 中的正式发表年。D10 的 SIGIR 和 D11 的 WWW 条目代表不同研究，后者额外比较接口，使用它的数据复查时按一个实验档案计数。[WebMall 论文](https://doi.org/10.1145/3805712.3808592) · [接口比较论文](https://doi.org/10.1145/3774904.3792893)
3. 纳入能说明判断边界、提供反事实/消融、正式的数据接口语义、接收者限制或真实工作结果的一手资料。普通 QA 的证据完备性、数据库完整性和事务语义仅在具有可迁移的比较时保留。工程设计提案可作“已经有人明确提出”的线索，不充当发表或有效性证据。工具状态、人工审核与用户实际决定分别记；删去没有一手依据的行业发生率、从工具调用数反推诚实性、从人工干预直接推断自然缺陷等结论。[二轮查新与淘汰](../NOVELTY_CHECK.md) · [历史及跨领域来源](transfer_catalog.jsonl)

## 按概念重做检索

这些短语是**复查式**，供另一位研究者在 ACL Anthology、DBLP/Crossref、arXiv、会议程序和作者仓库重复查找；不声称它们逐字还原初检时输入过的查询，也没有完整的搜索命中数或被排除论文总数。

| 待证伪问题 | 英文复查式 | 应保留的正反对照 |
|---|---|---|
| 未检出在何时能支持“没有”或“全部” | `"query completeness" incomplete database`、`closed world unknown negative evidence agent`、`exhaustive retrieval certificate scope` | 数据库已知完备条件、指定规则的闭合、CROWN-QA 同事实不同范围；必须另测有证据时过度弃答。 |
| 同一候选能否支持“最便宜” | `shopping agents cheapest across stores retrieval coverage`、`agent comparison scope exhaustive vs top-k`、`bounded sorted access threshold aggregation` | 四店都访问、同一实体是否识别、全域是否可保证、用户有没有要求输出解释。应保留能完整查询以及可凭可靠界限提前停止的设置。 |
| 现有方法能否主动获取所缺的证据 | `"when evidence is enough" requirement-directed search`、`search again abstain sufficiency certificate`、`agentic abstention infeasible information shopping` | 固定已见证据，比较继续搜索、限定结论和直接作答。区分完成有限个已列事实、证明比较域没有未覆盖的更优候选。 |
| 接手者能否利用信息，能否合法收到信息 | `recipient-aware handoff compression utility shared evidence pointer`、`on-demand context recovery agent communication`、`contextual integrity multi-agent recipient disclosure workplace` | HSC-Bench 的整任务通过率、Airbnb 人工处理时长、CI-Work 传达率和泄露率具有不同分母。另查 SCH、Bayes-Sufficient Compression、MNC、任务图治理以反驳“新型接手摘要”。 |
| 晦涩语句、未知事实与未知偏好能否分开 | `request ambiguity information completeness matched agent tasks`、`hidden intent shopping agents clarification`、`query intent vs environmental uncertainty user simulator` | 用户话语含糊也可能已经有充分信息；用户说清意图亦不能填补商店库存。对真人与模拟答复、空查询与显式失败、来源不同的偏好逐一换控制。[交互核查](interaction_search.md) |

## 额外反查找到的近期直接竞争

**Certify 已能主动搜索并交付可检查的充分性证据。** Zhang 与 Sun 的 2026 年 10 月预印本把问题拆为要求超图，按要求检索并检查实体匹配，对已连接证据计算 Horn 闭包，以导出目标或指出未满足的要求。正文 §3–6 涵盖 2WikiMultiHopQA、MuSiQue、有答案与去除必要事实的配对，并将强评审器放在相同证据上比较。原文还给出比较两个给定日期的派生要求。其证明依赖要求、证据链接和检索等前提；不能把“需要主动取证”或“可以给证书”当作候选 A 的新意。更具体的差别是尚未枚举的候选能否改变**整个比较域**的最优项，以及用户是否接受局部答案。若把范围界限写入 Certify 的要求节点即可解决该问题，新方法部分便不成立。[版本和作者](https://arxiv.org/abs/2610.34684) · [正文、命题 4.1 及表 2–3](https://arxiv.org/html/2610.34684)

**澄清和购物中的缺信息已经能够成对操纵。** MuddleBench（2026-12-03 预印本）对表面歧义及判断所需信息是否齐全建立匹配变体，报告单步澄清能力的变化不能直接转成原多轮任务的成功增益。EComAgentBench（EMNLP 2026 Industry）把需求分布在查询、用户资料和可询问的隐藏意图；这解决的是用户想买什么。二者限制“在购物中首次区分不同不确定性”的说法，仍需另证货源范围、排序保证及实际接受约束的作用。总稿补入 Certify（D28，正文深读）和 MuddleBench（D29，与 I16 跨组去重）。EComAgentBench 留在补查目录。[MuddleBench 原文](https://arxiv.org/abs/2612.05041) · [EComAgentBench 论文与发表信息](https://arxiv.org/abs/2606.17698)

## 数字抽查和证据上限

从 D11 原始 HTML 表格可独立读出 HTML、RAG 的总完成率 0.57、0.68；表 4 的 `Cheapest Product Search` 一行给 RAG 0.68、MCP 0.63，交易组则是 0.86、0.92。D11 表 2 明列最低价组有 26 题，表 4 是四模型平均 F1。我们的三个 `Cheapest` 子类合计也是 26 题，但复算单位为单模型归档的逐题精确通过。D03 的防御对照表给出 GPT-5 的 LR 从 11.21% 到 8.96%、CR 从 93.04% 到 81.01%，不可将两项都称为收益。D05 的 GPT-5.4 结构化交接得 92.76 的百分制均分，但全条件通过率 52.1%；全历史的对应通过率为 57.9%。多指标的表述与这些作者数据相符。[D11 长版](https://arxiv.org/abs/2511.23281) · [D03 原文](https://arxiv.org/html/2604.21308) · [D05 原文](https://arxiv.org/html/2610.36523v1)

WebMall 原档能独立核实的是商品 URL、调用回执及评分。26 题中 25 题首轮工具批次已经返回全部 gold URL，18 个最终集合精确匹配，7 个首轮完整却最终不精确。8 个不精确终态（含一项没有响应）按集合拆为 2 个只缺、1 个只多、5 个既缺又多。25 个有终态正文的均按要求仅给 URL；中间计划性语言不是面向用户的最终范围说明。一次任务能选中 gold，也不能证明已有证据足以保证全域最优或用户认可它。[独立复算输出](webmall_claim_check.json) · [固定实现与轨迹说明](WEBMALL_FINDINGS.md)
