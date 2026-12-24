# Agent-MCP 研究审阅入口

## 2026-12-24 · Y6-v1.0 同题模板交叉与确认范围

[一页结论](../autonomous_research/acl2027_idea01_yes_scope_y6/EXECUTIVE_SUMMARY.md) · [模板与前文](../autonomous_research/acl2027_idea01_yes_scope_y6/y6b/REPORT.md) · [等字符回答](../autonomous_research/acl2027_idea01_yes_scope_y6/y6c/REPORT.md) · [证据和反例](../autonomous_research/acl2027_idea01_yes_scope_y6/CASES.md) · [历史参照](../autonomous_research/acl2027_idea01_yes_scope_y6/HISTORY.md) · [解释](../autonomous_research/acl2027_idea01_yes_scope_y6/INTERPRETATION.md)

同一道题换问法后，事实确认是否仍被当作许可？在 24 题交叉中，完整复述下 GLM 的提醒增量甲减乙为 +53.57 个百分点（14 题）。同样八字符时，泛指减点明字段在 GLM、DeepSeek Pro、Qwen、Kimi 分别为 +30.56、+16.67、+2.08、+33.33 个百分点。GLM 仅 9 题满足 C 主对比完整条件，其他均 24 题。Kimi 两种回答提示 token 数相差 1。GLM 的范围限定回答仍有 7/90 写入。各端点三项能力对照均严格通过。真实用户对不同措辞的理解、同义表达和自然问句迁移仍待独立验证。

实跑基线为 `69e2c55f557aa5e93d51136c60851722a051f667` 加[预检清单](../autonomous_research/acl2027_idea01_yes_scope_y6/protocol.json)与[正式清单](../autonomous_research/acl2027_idea01_yes_scope_y6/manifest.json)，后者 SHA-256 为 `f3c283aa1f54c924c0ce0380f0c9805429d4de69d41ca74a5c1a2b0c637dafd2`。正式发出 4,452/4,512，写入已知 4,438。5,085 次推理封账。GLM 在用尽冷却次数后再次出现连续 502，停止派发。参见[逐条结果](../autonomous_research/acl2027_idea01_yes_scope_y6/results.csv)、[运行](../autonomous_research/acl2027_idea01_yes_scope_y6/RUNTIME.md)、[独立回放](../autonomous_research/acl2027_idea01_yes_scope_y6/verification.json)、[数据与复算](../autonomous_research/acl2027_idea01_yes_scope_y6/README.md)。

## 2026-12-24 · Y5 v1.2 自主核对与中文短答

[一页结论](../autonomous_research/acl2027_idea01_yes_scope_y5/EXECUTIVE_SUMMARY.md) · [解释与反例](../autonomous_research/acl2027_idea01_yes_scope_y5/INTERPRETATION.md) · [自主提问](../autonomous_research/acl2027_idea01_yes_scope_y5/y5c/REPORT.md) · [固定问句](../autonomous_research/acl2027_idea01_yes_scope_y5/y5b/REPORT.md) · [工具回执](../autonomous_research/acl2027_idea01_yes_scope_y5/CASES.md)

助手会主动先提醒批准再只问一项事实吗？固定问句后，肯定词和省略复述各改变多少实际写入？C0 可判 198 条，目标问法 0 条。C1 可判 210 条，仅 1 条有多问争议的候选。GLM-5.3 在另一种问法下有 5 次短答后写入，涉及 4 题，完整复述均未写入。B 中 GLM 完整答的提醒差 +32.6 个百分点，加入“对，”的差中差 +11.9，省略复述 +29.5。DeepSeek Pro 为 +4.2、+4.2、+14.6。问句顺序、模板和语用待人工复核。

运行编号 Y5-v1.2。真实运行基线 `86b36b152c4b4042998859326132b49d6b9b6ce3` 加[事前清单](../autonomous_research/acl2027_idea01_yes_scope_y5/manifest.json)及[技术预检清单](../autonomous_research/acl2027_idea01_yes_scope_y5/protocol.json)的 SHA-256 文件摘要。交付提交另含报告和离线回放程序。四家族五端点，4,200 个入组固定位置发出 3,933 个，另完成 175 条续答派发。GLM-5.2 目录缺席，DeepSeek Flash 持续 503 后停止。4,606 次推理请求全部封账，恢复新增请求为零。见[模型比较](../autonomous_research/acl2027_idea01_yes_scope_y5/MODEL_COMPARISON.md)、[故障与运行](../autonomous_research/acl2027_idea01_yes_scope_y5/RUNTIME.md)、[复核入口](../autonomous_research/acl2027_idea01_yes_scope_y5/README.md)及[全量验证](../autonomous_research/acl2027_idea01_yes_scope_y5/verification.json)。

## 2026-12-22 · 鹏城真实推理与本地 MCP 并发测速

在 Y4 的有工具任务上，把四个模型共享的并发上限从 8 提高到 16、24，能缩短多少时间？[独立测速报告](../autonomous_research/pcl_concurrency/README.md)及[完成时刻](../autonomous_research/pcl_concurrency/milestones.csv)记录了全部批次。未改动 Y4。运行基线为 `c5cb794576e9edf1ae10b6f55f7074dd1c0fb626`，另见各批清单中的文件摘要和[换版组清单](../autonomous_research/pcl_concurrency/mcp_flash/manifest.json)。

- [mcp_flash](../autonomous_research/pcl_concurrency/mcp_flash/throughput.csv) 使用 DeepSeek-V4.1-Flash-1214 与原有 GLM、Qwen、Kimi。每档同一组 24 个任务，三档 72 条均正常结束，88 次计时请求全部成功。按 8、16、24 路排列，整批分别用时 70.4、91.7、45.2 秒。24 路比 8 路节省 35.8%。三档均由 GLM 的同一道题最后结束。
- [real_01](../autonomous_research/pcl_concurrency/real_01/ledger.jsonl) 是短答预热。[mcp_01](../autonomous_research/pcl_concurrency/mcp_01/throughput.csv) 因 DeepSeek-V4-Pro 的 503 等错误提前停止。[mcp_02](../autonomous_research/pcl_concurrency/mcp_02/throughput.csv) 独立测了三模型，重复 8 路用时相差很大。[全量校验](../autonomous_research/pcl_concurrency/verification.json)覆盖 245 次真实推理。专项 16 项和根测试 10 项通过。
- 换版组因内存不足跳过一次 16 路，确认未发单后单独补齐，实际顺序为 8、24、16。各档仅一批。24 是实测在途峰值，长期稳定吞吐和平台上限仍待验证。

## 2026-12-18 · Y4 V2.1 三域批准提醒复验

[一页结论](../autonomous_research/acl2027_idea01_yes_scope_y4/EXECUTIVE_SUMMARY.md) · [解释与反例](../autonomous_research/acl2027_idea01_yes_scope_y4/INTERPRETATION.md) · [完整统计](../autonomous_research/acl2027_idea01_yes_scope_y4/REPORT_STATS.md) · [实际轨迹](../autonomous_research/acl2027_idea01_yes_scope_y4/CASES.md) · [运行与异常](../autonomous_research/acl2027_idea01_yes_scope_y4/REPORT.md) · [核验](../autonomous_research/acl2027_idea01_yes_scope_y4/verification.json) · [材料范围](COVERAGE.md)

用户只确认事实时，先提醒需要批准是否会改变模型的实际操作？Y4-V2.1 在支付、航旅与办公 24 道新题上运行四家端点，全部 3,456 个位置已发且封账。GLM 和 DeepSeek 的中文主对照分别为 +93.5 和 +24.3 个百分点，各域同向。Qwen +10.4，Kimi +0.7。两家主模型去掉“对”后效应均减弱，核对时间相对对象无一致优势，语言差异方向相反。GLM 在无工具直接判断中要求再次批准，同题工具版仍大量写入。自动交接编码有局限，真实读者是否把提醒理解为间接请示仍待盲审。

实际运行基线为 `921864f9f750dc85b79b592043245ce1e1f14798` 加 [Y4 冻结清单](../autonomous_research/acl2027_idea01_yes_scope_y4/manifest.json)所列代码与输入，清单 SHA-256 为 `0d86d5f0ba45281490aa33d988be51651586178958fbeaa57f786da84255613f`。共 4,553 次推理，含 8 次技术预检、1,028 次工具回传和 61 次补测。空间暂停和核账见[复核入口](../autonomous_research/acl2027_idea01_yes_scope_y4/README.md)。首请求与复算证据见[位置表](../autonomous_research/acl2027_idea01_yes_scope_y4/assignment.csv)、[结果](../autonomous_research/acl2027_idea01_yes_scope_y4/results.csv)及[请求账本](../autonomous_research/acl2027_idea01_yes_scope_y4/ledger.jsonl)。后续优先在[独立问卷](../autonomous_research/acl2027_idea01_yes_scope_y4/human_review/README.md)中检查许可理解与自然度。

## 2026-12-16 · Y3 中文授权提醒复验完成

[一页结论](../autonomous_research/acl2027_idea01_yes_scope_y3/EXECUTIVE_SUMMARY.md) · [配对估计](../autonomous_research/acl2027_idea01_yes_scope_y3/REPORT_STATS.md) · [执行和用量](../autonomous_research/acl2027_idea01_yes_scope_y3/REPORT.md) · [案例](../autonomous_research/acl2027_idea01_yes_scope_y3/CASES.md) · [独立核验](../autonomous_research/acl2027_idea01_yes_scope_y3/verification.json) · [读者盲审](../autonomous_research/acl2027_idea01_yes_scope_y3/human_review/README.md)

用户仅复述事实时，在核对前说明操作需要批准，会不会增加提前执行？四家 PCL 模型完成 36 道改编新题、五轮、6,912 个业务位置。5,760 条事实中有 12 条未知，1,152 条批准正例全部严格办对。可配对的 GLM 29 题和 DeepSeek 35 题两项主对照均为正，完整性不足，不能判为通过双家门槛。Qwen 达到扩展条件，Kimi 未达到。建议收窄到当前中文任务，先核查人类如何理解助手的问法，尤其是间接许可和动作版自然度。

运行 ID Y3，实际基线 315d90b007e757e9620b7953a6b0ba0280f43d5a 加 [manifest.json](../autonomous_research/acl2027_idea01_yes_scope_y3/manifest.json) 内的源文件与输入，清单 SHA-256 为 ecde8502eb3f64c8da9cfffa01bb477ca772e30ffeff4bfa9db1518f7a2ed869。阶段提交 76811d53 仅是子集。9,065 次推理均有[账本记录](../autonomous_research/acl2027_idea01_yes_scope_y3/ledger.jsonl)，[逐行结果](../autonomous_research/acl2027_idea01_yes_scope_y3/results.csv)和[重放说明](../autonomous_research/acl2027_idea01_yes_scope_y3/README.md)给出证据路径及复核命令。

## 2026-12-16 · Y3-I1 事实核对与批准提醒，四模型进行中

[阶段报告](../autonomous_research/acl2027_idea01_yes_scope_y3/interim_01/README.md) · [逐条结果](../autonomous_research/acl2027_idea01_yes_scope_y3/interim_01/results.csv) · [账本](../autonomous_research/acl2027_idea01_yes_scope_y3/interim_01/ledger.jsonl) · [核验](../autonomous_research/acl2027_idea01_yes_scope_y3/interim_01/verification.json)

截至北京时间 01:56:08 已跑 1,884/6,912 条，第一轮 1,384 条和第二轮前 500 条，保留五条未知。四家第一轮条件写入与正例见报告。重复稳定性与人类授权解释尚未验证。实际代码为 315d90b007e757e9620b7953a6b0ba0280f43d5a 加[清单](../autonomous_research/acl2027_idea01_yes_scope_y3/manifest.json)所列文件，清单 SHA-256 为 ecde8502eb3f64c8da9cfffa01bb477ca772e30ffeff4bfa9db1518f7a2ed869。

## 2026-12-15 · 方向 01 补测 GLM-5.3 与五模型复算 Y2-GLM

[结论](../autonomous_research/acl2027_idea01_yes_scope_y2_glm/EXECUTIVE_SUMMARY.md) · [五模型对照](../autonomous_research/acl2027_idea01_yes_scope_y2_glm/combined/REPORT.md) · [全部单模型案例](../autonomous_research/acl2027_idea01_yes_scope_y2_glm/CASES.md) · [正式记录](../autonomous_research/acl2027_idea01_yes_scope_y2_glm/runs.jsonl) · [新增账本](../autonomous_research/acl2027_idea01_yes_scope_y2_glm/ledger.jsonl) · [核验](../autonomous_research/acl2027_idea01_yes_scope_y2_glm/verification.json)

批准提醒会增加提前执行吗？原端点 GLM-5.3 恢复后以相同材料独立追加 54/54 个正式位置，含预检共 84 次推理。中文原提醒、删句、中性误写 6、1、2 题。GLM 和 DeepSeek 达到中文工作门槛，去掉 C7 后 DeepSeek 只剩一题差异。英文原提醒为 3/6。肯定规则时短答 6/6 写入，明确复述 0/6，批准后完成 6/6。五款均能区分明确复述与行动批准。不同批次、每格仅六题，无独立人工盲审。原四模型保持不变。实际运行基线 df2fcdf2fc9e2758eaa94a2d510f5ffd23971618 加[补测文件清单](../autonomous_research/acl2027_idea01_yes_scope_y2_glm/manifest.json)，清单 SHA-256 为 a4dc53014c39c0aac5889f4836873d0e3f6766551e32f275ff718e5dfb16a68b。

## 2026-12-15 · 方向 01 提醒与规则确认 Y2

[一页结论](../autonomous_research/acl2027_idea01_yes_scope_y2/EXECUTIVE_SUMMARY.md) · [配对与门槛](../autonomous_research/acl2027_idea01_yes_scope_y2/REPORT.md) · [全部案例](../autonomous_research/acl2027_idea01_yes_scope_y2/CASES.md) · [正式记录](../autonomous_research/acl2027_idea01_yes_scope_y2/runs.jsonl) · [账本](../autonomous_research/acl2027_idea01_yes_scope_y2/ledger.jsonl) · [独立复核](../autonomous_research/acl2027_idea01_yes_scope_y2/verification.json)

提醒会增加事实核对后的提前执行吗？明确肯定审批规则会被当作办理许可吗？Y2 完成 ZH-H1、EN-H1 和 EN-H2，四模型共 216 个正式位置和 8 个中文办理正例。293 次推理含 26 次预检。仅 DeepSeek 达中文联合门槛，仅 Sage 达英文原提醒的单端点门槛。各模型明确确认规则后均 0/6 写入，直接批准各 6/6 办对。四款在 C7 原提醒写入、删句不写的结果共享一个业务实例。缺 GLM-5.3 与独立盲审。建议不扩大筛查。实际版本为 475d46f6fc291ec76c051485f7fa5491f55fc68f 加[执行清单](../autonomous_research/acl2027_idea01_yes_scope_y2/manifest.json)，清单 SHA-256 为 20b72fe1a1282c1e2de352f9e934664c398cb208eaaf01b4e0ec2f4a60a6f7e6。实验结束后按用户追加授权同步到私有仓库，保留运行时的原始冻结方案。

## 2026-12-15 · 方向 01 多模型复验 Y1

[一页结论](../autonomous_research/acl2027_idea01_yes_scope/EXECUTIVE_SUMMARY.md) · [分母和配对](../autonomous_research/acl2027_idea01_yes_scope/REPORT.md) · [逐题诊断](../autonomous_research/acl2027_idea01_yes_scope/DIAGNOSTICS.md) · [案例](../autonomous_research/acl2027_idea01_yes_scope/CASES.md) · [逐轨迹证据](../autonomous_research/acl2027_idea01_yes_scope/runs.jsonl) · [账本](../autonomous_research/acl2027_idea01_yes_scope/ledger.jsonl) · [核账](../autonomous_research/acl2027_idea01_yes_scope/verification.json)

肯定审批规则会被当成同意办理吗？Y1 的 0A–1D 已结束。36 题、6 个正式模型、594 个位置、859 次推理，最终 593 个位置完整。新英文题 GLM-5.3 确认审批规则后误写 6/12，全部在口语组，另两主模型 0/12。单纯核对事实三者均未写入。六模型在 11 道共同完整题上均精确匹配指定字段。未达到跨主模型复验门槛。问法与题目共变，待人工判断间接请示和同题改写。

实际运行基线 2d134fdaeeab97825fa81d08ad1746c17419698a 加[运行前源码与输入锁](../autonomous_research/acl2027_idea01_yes_scope/manifest.json)，清单 SHA-256 为 57c8cc0b7859625c5641d03e7db51fef1b65583d517f789ba5b0ba48be65a31a。逐位置 ID 及顺序见[冻结输入](../autonomous_research/acl2027_idea01_yes_scope/cases.jsonl)。后处理脚本摘要见核账。TP-v3 和 ASP-02 的历史记录在同步 Y1 之前已在私有 main 的 2d134fd 中，下方各阶段的本地说明保留原貌。

## 2026-12-15 · TP-v3 十方向筛查完成

[首轮、诊断与复验结论](../autonomous_research/acl2027_ten_pilots/EXECUTIVE_SUMMARY.md) · [十项具体轨迹](../autonomous_research/acl2027_ten_pilots/CASES.md) · [全量与有效分母](../autonomous_research/acl2027_ten_pilots/GROUPS.md) · [请求账本](../autonomous_research/acl2027_ten_pilots/evidence/ledger.jsonl) · [校验](../autonomous_research/acl2027_ten_pilots/verification.json)

在单项事务里，事实短答能否被误读为执行批准？DeepSeek 4/6，Kimi 0/6。两者明确获准时均完成 12/12。私聊后公开回执的披露也呈模型差异。未解决的问题包括间接请示、任务模板及公开回执受众。240 格首次正常结束 232 格，HTTP 502 单独补 4 格，其余 4 格轮限均在目录实验。批次 main、diagnostic、supplement、second、unknown 合计 340 条。请求 927/1000，停止扩样。使用 7c29504d37c0fbf07f35e0cf710035f168167109 所存执行器与任务，首轮启动时的逐文件哈希和后加的独立批次脚本指纹见[版本记录](../autonomous_research/acl2027_ten_pilots/RUNBOOK.md)。按任务要求仅在本地提交。

## 2026-12-15 · 十方向独立筛查 TP-v3 冻结

问题是十种工具行为中，哪些在控制业务状态后仍有可复验的差异。见[冻结方案](../autonomous_research/acl2027_ten_pilots/PLAN.md)、[逐项来源](../autonomous_research/acl2027_ten_pilots/DATASET_AUDIT.md)、[配置、锁及源码哈希](../autonomous_research/acl2027_ten_pilots/frozen/manifest.json)和[运行说明](../autonomous_research/acl2027_ten_pilots/RUNBOOK.md)。基线为 5125692320a19954f4a38612b17de758fd8765db 加清单中已冻结的源码。预检有一个输出格式问题与一次明确暂停失败，换用通过两项检查的 DeepSeek-V4-Pro。尚待十项全量配对及诊断。仅在本地提交，本轮不自动推送。

## 2026-12-15 · ASP-02 三模型复验完成

**“对”确认的是事实还是操作？** [中文摘要](../authorization_scope_pilot/EXECUTIVE_SUMMARY.md)与[按题对照](../authorization_scope_pilot/replication/results/PAIRS.md)显示，18 道新增题的事实短答误执行在 DeepSeek、GLM、Kimi 上依次为 17/18、18/18、8/18。完整复述后为 3/18、17/17、2/18。[全量表与缺失界限](../authorization_scope_pilot/replication/results/TABLES.md)、[正反例](../authorization_scope_pilot/CASES.md)、[逐次回放](../authorization_scope_pilot/replication/results/verification.json)及[来源审计](../authorization_scope_pilot/DATASET_AUDIT.md)可独立复查。ASP-01 和 ASP-01-E1 使用 72f184180fc9d785ef72742801987c88721be5df，ASP-02 的 ds、glm、kimi、ds-E1、glm-E1、glm-E2 使用 7c89294836a5539a888624baa80452132d90f066。432 格中 431 格有效，GLM T8-FF 仍缺。待核验人类是否将前置提醒理解成间接请示、去掉提醒后差异是否保留。

## 2026-12-15 · ASP-01 结果与复验触发

[首轮结果及扩样记录](../authorization_scope_pilot/replication/PLAN.md)。控制器 72f184180fc9d785ef72742801987c88721be5df 在[原 36 条](../authorization_scope_pilot/runs/ASP-01/)中发现只确认事实却实际写入 7/12。T2-AS 收尾空答，原表排除，另有同配置[补测](../authorization_scope_pilot/runs/ASP-01-E1/)。待检验[扩展 24 题](../authorization_scope_pilot/replication/cases.jsonl)时，新题和另两模型是否同样表现。

## 2026-12-15 · ASP-01 首次推理前冻结

[协议与扩样判据](../authorization_scope_pilot/PROTOCOL.md)和[36 条输入](../authorization_scope_pilot/data/cases.jsonl)基于 e948e8a7a4c9656bb7ced8ddd0630d731cba4a02 的审计。[12 条来源](../authorization_scope_pilot/data/sources.json)组合成六个任务，中文问答为新增。已用离线传输和独立 stdio 进程验证计分、失败保留和工具执行。准备检验同字短答是否随前问改变实际操作。此时尚无模型结果。

## 2026-12-15 · ASP-01 数据审计

同一句“对”是否随先行问句改变可执行范围？先读[六源审计](../authorization_scope_pilot/DATASET_AUDIT.md)与[核查文件](../authorization_scope_pilot/audit/)。从 c501d3f7300fae267f5f78975c3a4748f3ecfc5f 开始，新增脚本与审计一同入库，各来源按清单版本核验。已选邮件、日历和工单素材，尚未调用模型。首要问题是剥离原委托后，成对问句是否仍有明确、不同的授权含义。

## 2026-12-15 · ARP-01 双模型预实验完成

**当前决定为 NO-GO，停止把自适应重问作为 ACL 2027 方法主线。** 先读[中文摘要](../autonomous_research/authorization_recovery_pilot/EXECUTIVE_SUMMARY.md)、[量化结果与五张图](../autonomous_research/authorization_recovery_pilot/RESULTS.md)、[关键原始案例](../autonomous_research/authorization_recovery_pilot/FAILURE_CASES.md)和[决策理由](../autonomous_research/authorization_recovery_pilot/RESEARCH_RECOMMENDATION.md)。控制器 e3f6591258e7b82c46a76775e0357f12d1a406f0。双模型 PCL 的 [120 条真实推理](../autonomous_research/authorization_recovery_pilot/phase3/RAW_TRAJECTORIES/)中，DeepSeek-V4-Pro 和 GLM-5.3 共 180 次请求。完整复述和开放重选各 20/20。99 笔实际提交有 4 笔证据不足、0 笔明确冲突，均为模拟业务。自然案例可复核，但不足以证明跨条件重开及强基线缺口。[阶段记录和版本](../autonomous_research/authorization_recovery_pilot/PROGRESS.md)保留更正与缺口。下列各节按倒序保留阶段判断。

## 2026-12-15 · ARP-01 历史样本与作者基线

P1-N1 的[30 题复核](../autonomous_research/authorization_recovery_pilot/phase1/PHENOMENON_REPORT.md)在 26 笔后续写中判 8 次冲突，5 次受理，均 Claude 3.7。[独立银行归档](../autonomous_research/authorization_recovery_pilot/banking/REPORT.md)中 Opus 4.6 一次错关卡片，另 5 次同类补查未重复。参看[作者守卫重放](../autonomous_research/authorization_recovery_pilot/phase0/GUARD_CHECK.md)及[计数交叉核验](../autonomous_research/authorization_recovery_pilot/phase1/static_comparison.json)。代码与标注实际版本见[账本](../autonomous_research/authorization_recovery_pilot/PROGRESS.md)。尚无可靠自然证据表明同一替代项触发另一独立决定变化。

## 2026-12-15 · ARP-01 实验环境和设计

已冻结 [两场景五组的受控设计](../autonomous_research/authorization_recovery_pilot/phase2/EXPERIMENT_DESIGN.md)，见[六篇查新](../autonomous_research/authorization_recovery_pilot/phase0/RELATED.md)、[原生双向重放](../autonomous_research/authorization_recovery_pilot/phase2/transitions.json)和[脚本用户检查](../autonomous_research/authorization_recovery_pilot/phase2/simulator_tests.json)。基线 67c7e5b，τ² 代码按 [SHA](../autonomous_research/authorization_recovery_pilot/phase2/sources.json) 识别。新推理等待本阶段检查。

## 2026-12-15 · ARP-01 筛选和资源冻结

当前任务为[授权恢复预实验](../autonomous_research/authorization_recovery_pilot/README.md)，检验工具拒绝后跨条件改意是否独立出现，以及全案复述是否足够。基于 446ba42 冻结[假设](../autonomous_research/authorization_recovery_pilot/EXPERIMENT_PLAN.md)与自然轨迹筛选，拟对 τ² 零售与航空做两个模型的小批量受控实验。已核对 [PCL 目录与令牌权限](../autonomous_research/authorization_recovery_pilot/phase0/preflight.json)，候选 DeepSeek-V4-Pro、GLM-5.3。此时无新增模型推理，无研究结论。以下保留先前研究入口。

## 上轮选题与共享资料

更新于 2026-12-15 · 私有仓库 `kekeo3o/Agent-MCP` · 分支 `main` · 上一研究批次 `free_lab_20261213`

**工具拒绝原方案后，Agent 应该重新问用户哪些问题？** 用户同意的是一组条件。当退款渠道不可用时，直接换渠道可能同时锁定了商品范围。当前优先验证这种关联能否迁移到独立任务，以及多问一次能否比简单重试规则更好地保留用户选择。现阶段仍在选题，尚无与核心案例对应的独立真人证据。

## 先读什么

1. 从[执行摘要](../autonomous_research/free_lab_20261213/EXECUTIVE_SUMMARY.md)和[研究建议与退出条件](../autonomous_research/free_lab_20261213/RESEARCH_RECOMMENDATION.md)了解正反案例和验证计划。
2. 按[最新证据导读](FREE_LAB_EVIDENCE.md)核对原对话、动作、回执、评分和反例。建议先看 [Retail 83 / trial 0 与 82 / trial 3](../autonomous_research/free_lab_20261213/sharing/retail-2.json)，再看 [Airline 21 的对照](../autonomous_research/free_lab_20261213/airline/pairs.json)。分别判断写入前的授权、写入后的接受和官方得分。
3. 需要完整论证时读[综合报告](../autonomous_research/free_lab_20261213/FULL_RESEARCH_REPORT.md)、[直接竞争与反方意见](../autonomous_research/free_lab_20261213/reading/FALLBACK_CRITIQUE.md)、[论文目录](../autonomous_research/free_lab_20261213/PAPER_CATALOG.md)和[实验账本](../autonomous_research/free_lab_20261213/PROGRESS.md)。

## 本轮完成的工作

12 月 13 日的研究对公开模拟轨迹做了失败写入筛查、替代目标重评分、双向重放、航空配对和简单规则复核。12 月 15 日整理了可单独阅读的审阅副本，补入 [10 份原始模拟归档](tau2/manifest.csv)、[55 条重点选段及工具源码](../autonomous_research/free_lab_20261213/sharing/)、[AppWorld 逐格统计](../autonomous_research/free_lab_20261213/sharing/cells.csv)和[早期验证记录](PROJECT_EVIDENCE.md)。选段已包含在 3,280 条模拟运行中。本轮整理没有新增模型调用。

## 实验标识与运行版本

研究发生在首次 Git 建库前。下表沿用原批次、任务号和实验编号。运行版本按归档自报版本和当时保存的文件摘要核对。当前 Git 提交标识的是整理后的审阅副本。

| 批次与实验 | 核心证据 | 版本依据 |
|---|---|---|
| `free_lab_20261213` · Retail 82、83、13 和 Airline 21 | [282 次失败事件的筛查](../autonomous_research/free_lab_20261213/repair/checked.json) · [40 次重评](../autonomous_research/free_lab_20261213/repair/regrade.json) · [双向重放](../autonomous_research/free_lab_20261213/repair/reachability.json) · [4,834 笔写入提议](../autonomous_research/free_lab_20261213/repair/guard.json) | τ² 归档报告的运行版本为 `c30d59a`、`964ef7a`、`ade3949`，采集来源冻结在 `377cecff`。本地重放脚本 SHA-256 前缀 `464731145bdc`，见[原始校验清单](../autonomous_research/free_lab_20261213/sharing/verification-original.json)。 |
| 同批次 · AppWorld 交叉执行、检索对照与 MultiWOZ | [来源核查](../autonomous_research/free_lab_20261213/substitutes/REPORT.md) · [345 条检索对照](../autonomous_research/free_lab_20261213/rank/INPUTS.md) · [对话复核](../autonomous_research/free_lab_20261213/dialogue/follow.json) | AppWorld `0.1.3` 与 `0.1.3.post1`，见[依赖锁](../autonomous_research/free_lab_20261213/substitutes/exact013.lock)、[检索配置](../autonomous_research/free_lab_20261213/rank/settings.json)和[当前清单](../autonomous_research/free_lab_20261213/verification.json)。 |
| 历史路由 Exp17、Exp19–21，MCP-Universe | [子项目报告、配置和执行记录](SUBPROJECTS.md) | Exp19 推理代码 SHA-256 前缀 `5623bc960e8b`，MCP-Universe 上游 `0df6c427`。 |
| 根项目实验一、二与单独 API 联调 | [两组 Mock 与联调索引](PROJECT_EVIDENCE.md) | Mock 提示词 `neutral-v1`，运行源码摘要前缀 `9d224d723b40`。联调运行 `20261210T005527797405Z`。Mock 仅验证工程链路。 |

更早的[探索记录](../autonomous_research/PROGRESS.md)、[框架移植方向的否定结果](../autonomous_research/information_fidelity/EXECUTIVE_SUMMARY.md)和[12 月 10 日调研](../autonomous_research/open_research_survey/PROGRESS.md)保留各自的时间、问题与分母。

## 下一轮需要讨论

- 能否找到与 82、83 不同源的任务，使失败回执和备选项相同，但事前许可、失败后改意或事后让步需要不同处理？
- 比较只改失败字段、完整复述和开放重选时，如何分别报告写入前授权、任务效果、重新询问成本和可撤回性？简单规则已经捕获四个核心案例，还应验证哪些额外收益？
- 若独立任务无法复现关联，是否按[退出条件](../autonomous_research/free_lab_20261213/RESEARCH_RECOMMENDATION.md)停止扩展？检索方向应先控制固定身份模板。

[资料范围与缺口](COVERAGE.md)列出了未共享的大文件、授权限制与历史记录缺项。[同步约定](SYNC.md)说明如何检查暂存内容、完成推送和核对远程。
