# 交互决策分支的检索、复核和候选淘汰

检索日为北京时间 2026-12-10。主索引按任务机制而非引用次数选 23 篇，含 2024 年 1 篇、2025 年 6 篇、2026 年 16 篇。7 篇读到正文的方法、实验及局限，其余核过作者摘要和正式目录或 arXiv 记录。下方专门反驳候选的补查来源单列，没有重复计入 23 或 7。没有进行模型推理。

## 路径和收录口径

| 路径 | 英文检索表达与追踪办法 | 纳入和排除 |
| --- | --- | --- |
| 谁提供信息、什么时候问 | “clarification timing long-horizon agent”, “value of information human-agent communication”, “tool calling unclear instruction ask answer act”, “clarify user or verify world”, “human attention cost agent ask search” | 有行动、可直接比较询问决定或可追踪信息代价。纯对话澄清保留一个 2025 对照，未把每篇模糊 QA 当作工具使用。 |
| 偏好、记忆与协作 | “long-lived agent preference update”, “interaction preferences personal agent”, “user choice pausing UI blind”, “construct preferences agents”, “proactive personalized tool calling” | 对比现实使用者、模拟用户、静态长期记忆。检索者把询问偏好与任务结果偏好分开。 |
| 改口、纠错与对象 | “dynamic goal revision web agent”, “interruptible agents”, “intent drift repair”, “retroactive prospective scoped revision completed actions agent workflows”, “rollback after agent commit reference evidence” | 保留执行中真正发生的修订，也保留只在执行前改口的工作作边界。自然错误、环境改变、用户改主意登记为不同对象。 |
| 接手者和证据传递 | “recipient-aware context compression”, “receiver-conditioned communication”, “handoff reference versus embedded read from shared store”, “sender gain receiver burden refresh raw compress”, “read-first capability-based context federation” | 优先研究原文、实际工程团队记录和正式期刊，排除把裸 KV 压缩误当成权限控制、把产品营销当成公开对照。查到直接反例后缩小假设。 |

入口为 ACL Anthology、PMLR、ICLR Proceedings、ACM DOI、NeurIPS 官方年度目录、arXiv、作者发布的 GitHub，辅助索引用于发现后回原站核验。以论文题名而非网页抓取时间核对身份。I03 在 NeurIPS 官方 2026 项目列表中有题名；I17 以 ACM DOI 确认 UIST；I04、I05 等索引中的“预印本”表示此次验证到的是公开稿，不等于证明没有其他发表记录。索引针对机制检索，不支持按年计数判断领域增速。[ACL Anthology](https://aclanthology.org/) · [PMLR](https://proceedings.mlr.press/) · [NeurIPS 2026](https://neurips.cc/Downloads/2026) · [UIST 论文 DOI](https://doi.org/10.1145/3746059.3747797)

## 原文与静态数据的复核入口

下表为实际读取的 PDF 原始字节 SHA-256；正文引述均为转述。arXiv 以后会出现修订，哈希可以识别本次证据所用文件。静态解析没有复跑作者的模型实验。

| ID | 页数 | SHA-256 |
| --- | ---: | --- |
| I01 | 18 | `1e3c70ae5256ddb90c0d3a2a808b8808eb7e16a5c4bb9d000a2f8b6c5f8048e4` |
| I02 | 28 | `def959b625902e0381ddbac6f25e042c8670f07435248e50a075fe8ef3945598` |
| I03 | 22 | `a708ef31a4a3e6afc04c5d7b6519b0889bd4078d64ba183587ebe0038b6ea1b8` |
| I04 | 97 | `27d08c99b34f5d6c74fe3f47ccf76b9d565707e0d450c8a71f13595766ddabb6` |
| I05 | 35 | `d2140bddffedb34c361b350bec88676aa3413106d8262c1752ad0ec55f15169f` |
| I06 | 24 | `4ab60e94f9d644efa742fed7ed977dba93beec4f35e1bf3ba432c3498c9ebe60` |
| I17 | 19 | `a0cb39ec8097c0008b429122fe805b34c3bea30f2cd47423d37585b8776e71cd` |

从 MemPABench 官方仓库固定提交 `45dea874cc5cf9dad4bec5646cd2456eaab5bc3a` 读取以下公开文件。对 YAML 仅用安全解析器读取键和长度，未运行仓库内代码，也未把角色人设内容复制到此报告。

| 文件 | SHA-256 | 读到的事实 |
| --- | --- | --- |
| [harness/metrics.py](https://github.com/mempabench/mempabench/blob/45dea874cc5cf9dad4bec5646cd2456eaab5bc3a/harness/metrics.py) | `cf4738421e143bd5d8efc04d5df23f4a128d8f3b8d5059ab2dc0877dcc050943` | 固定 28 个最终及 5 个事件前探针；计分要求各探针的数据齐全。 |
| [memory/conditions/oracle_preference.py](https://github.com/mempabench/mempabench/blob/45dea874cc5cf9dad4bec5646cd2456eaab5bc3a/memory/conditions/oracle_preference.py) | `276c8ddf7ee66b026bd201f292ea5afc5a93e1a0de9dafbd3214fba24d8e18b7` | 探针的目标单元格和所选设置的 `pa_instruction` 进入给模型的记忆字段。 |
| [forced_event_evolv_01.yaml](https://github.com/mempabench/mempabench/blob/45dea874cc5cf9dad4bec5646cd2456eaab5bc3a/tests/fixtures/authoring/forced_event_evolv_01.yaml) | `afd624ffb795c27df7bdd790b45a40135fe6b9f7f804e072bb8cbd652856f5e0` | 19,803 字节，顶层含 event_meta、task_execution、simulation、intervention_plan、preference_change；intervention_plan 有 6 项。这是作者的创作测试夹具，一份夹具不能估计分布。 |
| [preference_patch_matrix.yaml](https://github.com/mempabench/mempabench/blob/45dea874cc5cf9dad4bec5646cd2456eaab5bc3a/tests/fixtures/preference_patch_matrix.yaml) | `86f5f74ae90be32821231eaa5624ba385dc5b2d56b0cc72cbc3ae1c074fc81ec` | 3,540 字节，顶层有角色标识和两组矩阵条目。与单一全局偏好标签的假设不符。 |

## 哪些研究命题已被实验证明有人做过

| 候选 | 最有杀伤力的既有工作 | 处置及尚需的证据 |
| --- | --- | --- |
| 学一个决定「问、答、做、查」的分类器 | Ask, Answer, or Act；SAGE；ProUR 拆开用户意图与世界不确定性；MuddleBench 把表面含糊与可回答性交叉；Ask, Relax, or Act 已设“所有可行偏好是否共享同一可接受行动”的结构判据。[ProUR](https://arxiv.org/abs/2609.32255) · [MuddleBench](https://arxiv.org/abs/2612.05041) · [Ask, Relax, or Act](https://arxiv.org/abs/2610.03102) | 淘汰。换成 MCP 的函数 schema 或再增加一个 action 名称不构成科学问题。 |
| 按询问成本或提问时机减少打扰 | I01 直接计算动作的信息价值；I03 操纵信息出现的时机；I23 让多个代理共享单一人类的注意力，分别能问、自查、继续不相干工作，给出动态规划和 864 个合成案例。[VOI](https://aclanthology.org/2026.acl-long.1987/) · [时机](https://arxiv.org/abs/2605.07937) · [有限注意力](https://arxiv.org/abs/2610.41129) | 淘汰一般成本与时机命题。真人中断成本的测量和跨任务效用校准属于另一项高成本人机研究。 |
| 从记忆知道何时不问、何时发现偏好变化 | I04 显式测跨四个月交互偏好的改变与场景误用，I13 含前置获取、事后反馈，I15 含早问晚用，Morae 有实际盲人/低视力用户；偏好尚未成形也已有直接陈述。[MemPABench](https://arxiv.org/abs/2610.30485) · [PAHF](https://arxiv.org/abs/2602.16173) · [偏好构造](https://arxiv.org/abs/2606.30863) | 淘汰。把记忆库换成向量检索、给记忆添加情境名的简单做法均能用现有实验检查。 |
| 在用户改口后只重算失效工作并恢复正确终态 | REVISE 同时研究真实编码代理会话中的新用户消息与执行重叠，并按部分执行 DAG 的依赖重算；300 个修订／提交受控运行。DynaRev 在浏览器比较保留状态与清空，IntentFlux 更新活动目标。SecondChance 从自然产生的代理错误选取检查点测纠正及长期保留，问题成因与用户改口不同。[REVISE](https://arxiv.org/abs/2609.00643) · [DynaRev](https://arxiv.org/abs/2610.40133) · [IntentFlux](https://arxiv.org/abs/2609.32520) · [SecondChance](https://arxiv.org/abs/2611.31586) | 淘汰改口重规划及通用修复算法。状态重建、错误回执和完成已有工作也不能单独立题，有相应的受控实验。[回执与世界状态](https://arxiv.org/abs/2611.14654) · [HSC-Bench](https://arxiv.org/abs/2610.36523) |
| 问用户之前区分旧证据可否继续使用 | 2026-12-03 的研究直接操纵时间戳、后续事件与现有证据是否失效，同时设执行、核验、澄清和放弃；DelegationBench 也聚焦行动前的询问判断。[Risk-Aware Decision-Making](https://arxiv.org/abs/2612.05236) · [DelegationBench](https://arxiv.org/abs/2610.05532) | 淘汰粗粒度新鲜度／选择性行动命题，不从作者宣称的部署意义推断自然发生率。 |

## 单独反查：接手者要收原文、可验证引用，还是请别人转交？

**结论为淘汰一般方法。** 接手者能力与通信成本、依据能否重取来选择交接表示，已有实质性的理论、方法、工程选择和工具场景证据。暂未核到一篇在自然业务交接中把「文字／可解引用／请人代转」三臂按相同标准完整因子化的研究。三臂名称的特定组合不足以构成独立研究贡献。

- Xie 等的 receiver-relative bounded coordination 在六个基准上检查短消息、原始上下文和接收者有界解码，§§3.2、4.6 已建模接收方收益扣除通信成本并比较跳过、压缩、原始、升级接收者和刷新。相同协议的联合正确率在 ContextBench 从 0.633 升至 0.775，在 ToolSandbox 从 0.889 降至 0.653。该数是下一决策的联合指标；选择器部分是已有记录上的决策成本比较，不能推成现场运行的延迟收益。此文进入 NeurIPS 2026 官方名录。[正文](https://arxiv.org/html/2610.03769v1) · [会议名录](https://neurips.cc/Downloads/2026)
- Zheng 等的 SCH 将紧凑状态与可寻址的动作／观察证据独立保存，后续按需重取。150 个 SWE-bench 任务的恢复对照，作者报 Pass@1 从 80.0% 到 86.9%。它已有「语义备忘＋可取回凭据」机制；对多组织间访问授权的泛化不由这个实验支持。[作者论文](https://arxiv.org/abs/2611.24357)
- Microsoft 公开的 A2A 实践将“仅传 contextId，接手者从共享存储取”和“将上下文嵌入消息”作直接选择，明确讨论接手端能否得到凭据、是否共享基础设施、额外读取和消息体成本。最终选嵌入与该项目的服务隔离需求有关。这是实际工程决策记录，缺少同一批任务三臂实测。[工程作者记录](https://devblogs.microsoft.com/frontier-engineering/a2a-context-passing-multi-agent-systems/)
- Valdivia-Segovia 等在六模型、五种行为场景中把角色／能力门控的读取、原生点对点传输以及补上同一策略执行与日志的点对点传输作了对照，共 2,475 次运行。它已覆盖“访问能力改变接手证据”的实验邻域。补齐控制点后若干差距消失，说明只对比一套少了检查的裸协议会产生假增益。[IJACSA 正刊](https://doi.org/10.14569/IJACSA.2026.0171094)
- CacheBack 让接收者提供本地信息需求，由发送者据此压缩 KV 缓存，已经实测 receiver-conditioned compression；HSC-Bench 针对接手状态的恢复与继续执行。早在经典指称实验，发送者也按听者能否解析和表达成本选择描述。这些分别约束一般压缩、接手机制和语言层新颖性；它们不等同于读取权限本身。[CacheBack](https://arxiv.org/abs/2609.32046) · [HSC-Bench](https://arxiv.org/abs/2610.36523) · [指称沟通成本实验](https://alpslab.stanford.edu/papers/2013DegenFrankeEtAl.pdf)

只有在公开真实交接记录中可分别观察原发送者、接收者、独立可读资源、表达方式、实际重取及接手结果时，才值得讨论窄描述性工作。例如，精确测在接手方确有独立来源时为何还要再次要求转交。缺少接收方可见权限与可用证据清单时，不能从未访问推定无法访问，也不能把重复询问解释成鲁棒性缺陷。若需构造全部权限和成本才能出现现象，这项降为受控教学用例。此处没有运行该实验。

## 留作数据可得性检查的一项语言现象

“以后都按 B”与“把刚才那项也改成 B”可能对同一个临时草案规定不同的追溯范围。问题是人机协作中用户是否经常需要标明这一范围，以及当时双方有没有证据足以辨认所指对象。研究对象是自然发生的指令修订及双方的共同理解。生成这样的最小对很容易，却无法证实现实需求。DynaRev、REVISE、MemPABench、IntentFlux 和 Morae 的已有覆盖共同压低此方向的新颖性。[REVISE](https://arxiv.org/abs/2609.00643) · [MemPABench](https://arxiv.org/abs/2610.30485) · [Morae](https://arxiv.org/abs/2508.21456)

最低投入的可否定检查可以冻结公开 WebLINX 的 100 个 demo ID，以 ID 的确定性哈希抽样，两名标注者先独立看画面和对话。逐一记录是否发生显式修改、已执行到哪一步、能否用相邻动作或回执确认对象、用户有无指明既有对象应否更新。按每个 demo 的全部 eligible 修订报告分母；证据不足单列。预先约定若不足 5 个可独立核实的实例，或同意率不足以稳定判定追溯范围，便停止这条自然数据路线。若另一批人类演示只有按说明完成的顺序性指令，也应报告筛选为零。该方案尚未执行，WebLINX 的演示员及指导者也不能直接代表部署中的普通用户。[WebLINX 论文与数据入口](https://proceedings.mlr.press/v235/lu24e.html)

