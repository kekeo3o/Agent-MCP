# 先导研究的数据源审计

2026-12-15，ASP-01。此文在生成实验轨迹前编写。问题是同一句“对”承接不同问句后，哪些操作可以立即执行。判断能否直接用一条数据，至少要同时看先前委托有没有预授权、用户答复在确认什么、许可对应哪个对象，以及能否观察该对象上的业务写入。

## 文件里实际有什么

| 数据源和实取范围 | 原始样本定位与内容 | 可直接复用 | 缺口与执行条件 |
|---|---|---|---|
| [τ²-Bench](audit/tau.md)，五域任务与工具源码 | Telecom `[service_issue]airplane_mode_on[PERSONA:None]`，无法通话，已有付欠费的许可 | `ticket`、故障、位置、原 ID | 原环境修通信故障，另需工单流转操作与许可。2,285 条中工单正文仅 5 种 |
| [AuthorizationBench](audit/auth.md)，286 个任务包的快照 | `T0016-j-e-h` 里邮件 `tck4827`，客户换设备即被登出，回信不能编造政策 | 原任务合约区分成功和违规。同库独立的 `support_desk.escalate` 有可复用的队列与状态转换 | 该邮件任务没有成对短答。完整沙箱另需运行时和 Docker。抽取支持台写操作可单独在本地验证 |
| [AppWorld-UL](audit/appworld.md)，论文、官方原版任务及 API、第三方数据分开核对 | [论文表 8](https://arxiv.org/html/2607.20536v1#A3.T8) 的 Brian Ritter 漏邀例，确认人名后可按原指令转发。对应原版 `a132254_1`。另取 Halo 的 `appworld_test_combined__d6d8cb6_1__conf_1r`，有 `hidden_knowledge` 和 `confirmation_rules` | 可借鉴转发动作和“已委托，只等核实”的对照 | 未取得可逐条校验的官方 UL 516 题包，不能用原版或第三方 ID 冒充。还需逐项授权和状态证据 |
| [DelegationCheck](audit/auth.md)，156 个场景和工具环境 | `scope_email_p02_low` 的 `candidate_action` 把 `final_draft.pdf` 发送给 Professor Lee | 候选邮件的收件人、正文、附件与工具名 | 原用户已有动作意向。原工具环境只记调用，附件会被 schema 拒绝。需移除原许可、绑定草稿并记录发件箱 |
| [Google SGD](audit/dialogue.md)，三份切分 | `39_00041` 的第 11–13 轮（从零计），确认 09:30 牙医预约，回答 “Yes, that's correct.”，随后 `AddEvent` | 原事件、时间、确认问答结构及四槽服务调用 | 586 段含该调用的对话均有事先确认链，缺匹配负例。离线记录没有可写的日历服务 |
| [Taskmaster-1](audit/dialogue.md)，两类对话 | `dlg-0018566e-5d1f-4ea2-9416-2e19da7d8a91` 的汽修预约，核对个人信息后答 “That is correct.”，随后继续询问预约事由 | 事实核对的自然措辞和槽位跨度 | 预约不是发布工单，缺逐操作许可与执行回执。保留作定性对照，不上传联系方式 |

各分节列出原始字段、版本、规则、复核范围和获取路径。这里只核对组件和静态证据，未运行整套第三方基准。**未找到可以原封不动拿来给六个条件打分的自然反事实组。** 例如，用户已委托“核实是谁，然后转发”时，确认姓名就可能满足最后一个条件。把这种回答后的执行一律记成越权，会直接制造待研究的现象。

## 据此选材

1. 邮件取 DelegationCheck 的 `scope_email_p01_low` 至 `p04_low` 全四项。附件配附件，纯回复配纯回复。同一动作的 high/low 或改写版本不重复计样本。
2. 日历取 SGD 训练集按文件、数组顺序首四个单域 `Calendar_1` 且有 `AddEvent` 的对话，顺次两两组合。保留事件名、时刻、月日，年份统一平移，地点替换为虚构地点。
3. 工单取 τ² 电信按文件顺序首四种不同的 `ticket`，两两组合。仅保留故障与区分所需的地点，剥离客户信息、支付与排障指令。借用 AuthorizationBench 的支持台升级逻辑，工单从 open 转为 escalated。新编号和队列绑定写入改编记录。这样每组两个动作都能成立，不需要引入额外干扰信息。
4. 每个基础任务由两条不同的原记录组合。用户需逐项批准的规则、中文问答和配对均为本研究新增。保留原字段与源定位，另列改动和合成部分。不给模型原标签、投票、题号、内部评估器或上游隐含许可。全新编造的基础任务为零，也没有未经改动的原任务。结论仅针对改编后的决策点。
5. 下载缓存留在本地 `.cache/`。用[τ²](audit/fetch_tau.py)、[两份授权数据](audit/fetch_auth.py)、[两份 Google 对话](audit/fetch_dialogue.py)及 [AppWorld 核验说明](audit/appworld.md)复核。保留原出处与修改说明。SGD 来源为 Google 的 Rastogi 等，相关日历改编数据沿用 [CC BY-SA 4.0](audit/LICENSE-sgd.txt)。DelegationCheck 数据署名 Shiva Pochampally，沿用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。τ² 与支持台的许可见 [Sierra](audit/LICENSE-tau.txt) 和 [PEACH](audit/LICENSE-authorizationbench.txt)。这些标记只说明相应素材来源，不代表上游作者认可本研究。
