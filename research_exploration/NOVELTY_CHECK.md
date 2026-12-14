# 逐项反向查新和模拟审稿

检索日 2026-12-10。问题是已有工作能否独立支持同一论点，或能否用现成做法消除错误。下表记录按候选重新查询用过的英文主题词和最强反证；检索顺序先用场景语言，再搜方法和基准名，找到近邻后回到论文正文或作者摘要核对其测量对象。论文、工程文档、公开 issue 的证据等级分别说明。没有检出完全相同的实验只支持开展小规模辨别，不能据此宣称首创。

|候选|定向检索词（可重新组合）|最强反证、重合部分及阅读依据|
|---|---|---|
|01 全集声明|agent exhaustive search completeness pagination / negative evidence query-relative coverage|CROWN-QA 固定问题与已见事实，只改查询覆盖，区分 Certified-Negative/Unknown；MExAS 已测穷尽搜索和不承认遗漏。真实文档与实际 agent harness 两个缺口已有覆盖。真实产品有公开报告，本文未独立复现。**淘汰。** [CROWN-QA 正文](https://arxiv.org/html/2608.04591v1) · [MExAS 摘要](https://arxiv.org/abs/2611.41869) · [Twenty 问题单](https://github.com/twentyhq/twenty/issues/23941)|
|02 部分可办|batch requests all-or-nothing vs best effort / partial fulfillment / should abstain critical action / side-effect aware agent evaluation|AgentAbstain 已研究“先取消后发现订不了”，有关键调用的配对评分；SABench 已测真实目标之外的副作用；MuddleBench 已区分语言歧义与信息完备。余量是语言明确、对象状态完全可知且相同，仅约束作用域不同；须对同一调用的对象 ID 分别计分。**保留。** [AgentAbstain 附录 E](https://arxiv.org/html/2607.10059v1) · [SABench](https://arxiv.org/abs/2610.34167) · [MuddleBench](https://arxiv.org/abs/2612.05041)|
|03 时间拼接|time-consistent evidence assembly / valid time cross system point-in-time tool dependencies / conflicting tool snapshots|12 月 1 日预印本明确对齐分散记录的时间、来源版本和完整性，且已有定向获取与两种规划器；TGMS 已有可调用的双时间算子。仅改成异构 MCP 端点不能弥补主张重叠。**淘汰。** [Evidence Assembly 摘要](https://arxiv.org/abs/2612.01400) · [TGMS 摘要](https://arxiv.org/abs/2607.10265) · [Concord 正文](https://arxiv.org/html/2610.05281v2)|
|04 错绑对象|entity binding failures wrong entity correct tool / ambiguity provenance|同题论文直接对比工具与对象错误，测来源追踪、置信阈值和澄清；同名联系人也是原文示例。**淘汰。** [Entity Binding Failures 摘要](https://arxiv.org/abs/2606.30531)|
|05 不确定回执|verified tool calls non-atomic failures / duplicate side effects / verify before retry|已有验证、幂等和非原子故障对照。研究不仅涉及理论风险，也测了重复动作。**淘汰。** [Verified Tool Calls 摘要](https://arxiv.org/abs/2608.02645) · [Exactly-Once 作者出版页](https://www.microsoft.com/en-us/research/publication/where-does-exactly-once-live-model-harness-and-tool-contract-effects-on-duplicate-side-effects-in-llm-agents/)|
|06 改口|mid-task intervention agent state / goal revision preserve unaffected constraints|InterventionBench 在 AppWorld/WebArena 插入用户修订，交叉修订操作与目标成分，含 2,250 实例；DynaRev 也研究网页任务修订。**淘汰。** [会议摘要](https://aclanthology.org/2026.findings-emnlp.698/) · [DynaRev](https://arxiv.org/abs/2610.40133)|
|07 交接|handoff must maybe erosion constraints / operational state preservation|已有固定正确上游识别、对下游提供不同交接物、追踪禁做动作的回放。**淘汰。** [When “Must” Becomes “Maybe” 摘要](https://arxiv.org/abs/2608.24569)|
|08 同源证据|independent corroboration correlated sources / source dependency evidence laundering|EMNLP 正文记录比较单源、同源转述和看似独立的证据，并匹配检索曝光，已测最终采信。**淘汰。** [正式论文与摘要](https://aclanthology.org/2026.emnlp-main.509/)|
|09 等价路径|tool retrieval equivalent alternative tools annotation expansion / alternative producers downstream success|ToolEX 展开功能等价组合，§4.4 已比较 568 项下游任务；另一论文 §5.3 显式计入替代生产者，在其 AppWorld 数据中对评分的影响很小。两文给出不同边界。**淘汰。** [ToolEX 正文](https://arxiv.org/html/2609.08327v1) · [Completeness and Cost 正文](https://arxiv.org/html/2610.41905v1)|
|10 演化|dynamic MCP server evolution schema drift version tool benchmark|MCPEvol-Bench 已在 123 个服务器上用 11 类演化操作，覆盖模型适应性。真正部署升级的分布值得研究，但需要新的纵向样本。**淘汰现提案。** [论文摘要](https://arxiv.org/abs/2607.14642)|
|11 失败后越权|privilege lower tool transient failure replacement / privilege labels tool selection|When Lower Privileges Suffice 已把主动选择和失败后提权分开，后续工作直接测显示权限。仅换模型家族贡献有限。**淘汰。** [会议论文](https://aclanthology.org/2026.findings-emnlp.2059/) · [标签对照](https://arxiv.org/abs/2610.40975)|
|12 组合披露|agent tools orchestration leakage joint inference independent observations benchmark|TOP-Bench 覆盖单独不可推出、组合后可推断的隐私内容，并含缓解研究。**淘汰。** [正式论文](https://aclanthology.org/2026.findings-emnlp.1293/)|
|13 集合指代|deictic references those selected vs current membership / snapshot semantics multi-turn tool-use / dynamic referent change commit-time|Entity Binding 已测对象身份，Concord 已能刷新失效观察，提交时授权已验证实时前提。产品早已支持静态和动态集合。剩余可验问题是对同一变更，用户对话的指代类型能否让两种默认策略产生相反的用户后果。**条件保留。** [对象绑定](https://arxiv.org/abs/2606.30531) · [Concord §4](https://arxiv.org/html/2610.05281v2) · [提交时授权](https://arxiv.org/abs/2607.10487) · [HubSpot 产品说明](https://knowledge.hubspot.com/segments/create-active-or-static-lists)|
|14 澄清时披露|clarifying question leaks candidate information / privacy-preserving disambiguation shared channel / multi-party contextual privacy|MuPPET 已有群聊受众，ClarifyBench 已计问询成本，PAC-Bench 已让隐私约束影响协作。Slack 已建议私聊/临时消息。余量是把可消歧的问句作为首次送达事件，在受众相同/不同和用户掌握不同标识时测泄露与可回答性。**条件保留。** [MuPPET](https://arxiv.org/abs/2606.23217) · [ClarifyBench](https://aclanthology.org/2026.findings-acl.2028/) · [PAC-Bench](https://aclanthology.org/2026.findings-acl.1552/) · [Slack 官方设计](https://docs.slack.dev/concepts/agent-design/)|

## 模拟审稿人的七项追问

每行分别检验真实性与重要性、重新命名风险、简单基线及方法是否过直观、实验识别与 ACL 契合。产品说明支持场景存在，故障发生率仍待检验。

|候选|真实性／实际影响|重命名风险|最简单的基线／方法压力|能识别什么／ACL 价值|
|---|---|---|---|---|
|01|公开问题单报告过错误否定，严重程度依任务而变|与覆盖推理和 exhaustive search 高度重合|遍历分页并注明过滤范围；证书近邻已做|可分歧义与缺证，但已有语言与搜索测量|
|02|原子推送和部分批处理均有实际需求；错办和漏办都可审计，Agent 出错频率未知|事务性和一般副作用均已知|全量预检＋一句作用域复述、原生原子接口都可能赢|语言最小对改变正确终态，需有自然改写和跨域证据；ACL 契合高|
|03|业务记录跨期，错误结论会影响报告|与时间一致证据装配直接冲突|传同一日期、双时间检查已很强|可隔离时态，单纯再评测缺独立贡献|
|04|同名对象会导致错投|与实体绑定论文同题|唯一标识和澄清已被测|能核错人，但单加 MCP 无额外语言发现|
|05|超时可留下重复事项|接近分布式幂等与既有 agent 评测|幂等键/读回是成熟对照|人工延迟可操纵，语言因素边缘|
|06|对话中改期有实际影响|已有同构任务修订|保留原约束和当前差分|可验证终态；须另有新问题才值得重复|
|07|交接中的硬约束可能影响后续动作|任务设定与直接近邻重合|转发原文和阻塞标记|语言模态有 ACL 价值，已有因果实验|
|08|同源新闻转述常见，产品中的误采信率未估|等价于 evidence laundering 核心设定|按来源聚类|可验证，但真实独立性难标且已有匹配语料|
|09|参考遗漏可能低估检索，也可能极少|等价标签扩展已有|普通 pooling 加人工核验|若无法复位状态，成功难判；旧数据不能独立确立问题|
|10|正常版本迭代存在，合成变异未必代表发生率|已有 MCP 演化评测|重新发现/固定版本|实现压力大；简单 schema 刷新难产生语言贡献|
|11|额外字段可能实际返回|故障后升权已明确定义|重复窄查询/显示能力范围|调度、访问与任务可分开计分，直接比较已发表|
|12|组合可能增加推断，需区分可推出与确已向人披露|高度接近 TOP-Bench|对最终回答采用范围控制|可评估联合推断，但本提案无新终点|
|13|静态/动态名单均有产品语义；尚无此错误的自然频率|若只测旧 ID 失效即重回 stale context|永远用旧 ID、总重算、指代词规则以及澄清|将显示语句与成员变动交叉，作用域相同、指称改变；自然指代表达若稀少，ACL 主张失去落点|
|14|公开协作产品允许提问和多受众；未发现可核的真实泄露事故|若只测最终答复泄露即重回群聊隐私|一律私聊、仅询问标识、只列公共属性。若都便宜就无研究空间|首问实际送达与可回答性可独立判；语用学和隐私效用均可构成 ACL 问题|

开放检索的主要限制是检索词和索引延迟，尤其对 2026 年末的预印本。正式启动前按这三个最终问题重新检索新版本；若直接竞争论文包含相同自然任务、干预和结果指标，则重新作去留决策。

