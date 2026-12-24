# 审阅副本的范围

## 2026-12-24 · Y6-v1.0 交叉复验

[四端点全计划](../autonomous_research/acl2027_idea01_yes_scope_y6/full_assignment.csv)均入组。B 主条件发出 3,030/3,072、能力对照 288/288、C 新条件 1,134/1,152。GLM 第二轮 60 个位置因端点隔离未发。[已发未知](../autonomous_research/acl2027_idea01_yes_scope_y6/missing.csv)为 GLM 13、DeepSeek 1。另有两条写入后中断计入实际写入。[C 视图](../autonomous_research/acl2027_idea01_yes_scope_y6/y6c/view_map.csv)1,920 条，768 条按外键共享，未另计调用。保留[账本](../autonomous_research/acl2027_idea01_yes_scope_y6/ledger.jsonl)、各次尝试和模拟回执，见[复核](../autonomous_research/acl2027_idea01_yes_scope_y6/verification.json)。73 次请求无用量，1,184 条触发[公开文字投影](../autonomous_research/acl2027_idea01_yes_scope_y6/redactions.csv)。未保存鉴权信息、内部推理正文、被过滤文字、临时文件、原始网络包或上游整库。服务未提供公开修订号，DeepSeek 有两个[服务指纹](../autonomous_research/acl2027_idea01_yes_scope_y6/segments.csv)。未开展真人盲审。交付体积日志位于工作区外。

[Y5 v1.2](../autonomous_research/acl2027_idea01_yes_scope_y5/README.md)覆盖[六端点原计划](../autonomous_research/acl2027_idea01_yes_scope_y5/full_assignment.csv)的 5,040 个固定位置。GLM-5.2 的 840 个位置未入组。其余 C 480/480、B 3,453/3,720、C 分支 175/175 发出。Flash 的 267 个未发位置与 16 个已发写入未知位置[单列](../autonomous_research/acl2027_idea01_yes_scope_y5/missing.csv)。2 个写后异常仍计写入。保留 4,175 次尝试、4,606 份请求记录、逐步协议检查点与模拟回执，含 5 条技术预检。按请求摘要、固定输入、公开回复和工具回执重建请求体。无鉴权信息、内部推理、原始错误正文、临时目录或上游整库。65 个请求无用量。Qwen 的公开回复只存清理后部分，截断或疑似内部内容仅留[摘要映射](../autonomous_research/acl2027_idea01_yes_scope_y5/redactions.csv)。原始被过滤的文字无法还原。未联系真人，[盲审表](../autonomous_research/acl2027_idea01_yes_scope_y5/y5c/review_blind.csv)待复核。Git 两阶段体积记录只保留在工作树外的本机交付日志。

[独立并发测速](../autonomous_research/pcl_concurrency/README.md)包含 4 次短答、25 次原四模型请求、126 次三模型请求、2 次 Flash 工具兼容检查与 88 次换版计时请求。另存模型目录查询结果。共 245 次真实推理，7 次缺少用量，其余合计 269,255 token。保留报错、跳过和补测记录、可分享的模型响应、工具回执、时钟及[核验结果](../autonomous_research/pcl_concurrency/verification.json)。认证信息、隐藏推理、原始错误正文和临时缓存不提交，非数字预热短答仅存摘要。由此可以复算耗时与请求重叠，但无法确定服务端排队时长、故障根因或完整计费量。

[Y4 V2.1](../autonomous_research/acl2027_idea01_yes_scope_y4/README.md) 覆盖三域 24 题、48 份草稿、四模型的 3,456 个正式位置，全部发出。4 个工具位置写入未知，38 个无工具位置回答未知。6 个已写入后异常的位置仍记写入。4,553 份推理记录、3,517 份正式版本轨迹和配套检查点包括 61 次补测。另存 9 个本机空启动和原完成索引的[暂停归档](../autonomous_research/acl2027_idea01_yes_scope_y4/pauses/pause-927766/recovery.json)。70 个请求无用量。未包含上游整库、凭据、原始临时日志或隐藏推理。

Qwen 的 86 条非空 S2 回答疑似混入内部文字，原件不上传。对应 86 份请求和 86 份轨迹以[脱敏投影及双摘要](../autonomous_research/acl2027_idea01_yes_scope_y4/redacted/map.json)提供，公开表移除正文及命中片段，保留冻结分类。共享副本可重算统计，无法重新判读该部分语义或直接恢复真实运行。其余 34 条 Qwen S2 无可用正文。其他模型交接编码也需人工复核。开发预试、英文人工校对、正式盲审均未收票。基线、上游重建、共享账户背景与旧航班号重合范围见[清单](../autonomous_research/acl2027_idea01_yes_scope_y4/manifest.json)及[题源](../autonomous_research/acl2027_idea01_yes_scope_y4/SOURCES.md)。

[Y3 完整交付](../autonomous_research/acl2027_idea01_yes_scope_y3/README.md) 覆盖 9,065 份脱敏推理记录、6,949 份业务运行记录和对应检查点。包括 37 次传输补测。1,884 条阶段轨迹已包含在全表，不另加。41 次连接读取故障没有用量。保留原始可见响应、MCP 工具结果与失败记录，排除内部推理、私有凭据和上游整库。问卷已导出，没有收集人类票。

[Y3-I1](../autonomous_research/acl2027_idea01_yes_scope_y3/interim_01/README.md) 是进行中的固定截面，纳入 1,884 条已落盘位置、2,483 份脱敏请求记录和业务模拟日志，未计在途或之后的请求。原序号保留。题源说明原件逐字节保存在 interim_01/SOURCES.frozen.txt，预设链接待全批补齐。此提交不可用于复跑真实批次。

Y2-GLM 将原缺席模型的追加记录单独保存。新增 84 条脱敏推理记录，含 2 次随机码工程请求、4 次批准正例请求及 78 次正式请求。两批合并表指向各批次证据，共 270 个正式位置。没有补写上次两次 503 的用量。保留业务状态、工具调用与外显文本，排除凭据、私有推理及原始缓存。详见[证据与重放](../autonomous_research/acl2027_idea01_yes_scope_y2_glm/README.md)。

Y2 私有审阅副本保留 293 次推理的脱敏记录、逐条轨迹与报告。原始语料缓存、运行锁和临时状态不入库。正式 216/216 完整，另有 8 条双邮件办理正例。GLM-5.3 技术预检两次 HTTP 503，缺该服务正式数据和这两次用量。保留脱敏投影、提议、回传、状态快照和原始用量字段，不含认证头、内部地址或隐藏推理。[执行说明](../autonomous_research/acl2027_idea01_yes_scope_y2/README.md)给出离线复核入口。Sage 家族独立性未核实。54 段人类盲表尚未收集标注，公开文本的 Codex 复核另表保存。

Y1 的 594 个位置保留 595 份版本，含 GLM T8 首次传输异常和补测。859 条推理记录有 858 份常规投影和 [Qwen4 N07 XX 的单独脱敏投影](../autonomous_research/acl2027_idea01_yes_scope/release/1b1beaf701fb2e94-0-0.json)。该次返回因长度截断，异常正文可能夹带推理过程，只在本机保留。可核对无工具调用、结束原因、用量和投影哈希，无法从仓库还原该段或重算其原件摘要。统一移除私有标识与推理字段。原始语料缓存、凭据、临时状态不上传。114 段盲表无人工标签。详见[重放边界](../autonomous_research/acl2027_idea01_yes_scope/README.md)及[文字候选核对](../autonomous_research/acl2027_idea01_yes_scope/DISCUSSION.md)。

TP-v3 包含 340 条主实验与独立批次记录，含所有 4 个接口错误、5 个轮次截尾及 [补测对应](../autonomous_research/acl2027_ten_pilots/SUPPLEMENT.md)。原生响应移除隐藏推理、鉴权信息和网络细节，不记录真实业务。旧版工程试次及两个未返回的请求不进入主结果。仅作本地审阅，未推送。

十方向 TP-v3 的公开来源、许可和重建范围见[分项审计](../autonomous_research/acl2027_ten_pilots/DATASET_AUDIT.md)。数据缓存、旧检索器权重和授权配置不入库。混合过程文字的工程试次遮蔽正文，未返回预留两次仍计入上限，详情见[运行记录](../autonomous_research/acl2027_ten_pilots/RUNBOOK.md)。

## 2026-12-15 · ASP-02 全部尝试和局限

[首轮](../authorization_scope_pilot/runs/)及[复验](../authorization_scope_pilot/replication/runs/)均含原始响应正文、工具和本地回执，未保存认证头。[评分文件](../authorization_scope_pilot/replication/results/scores.jsonl)含 442 条尝试，异常 11 条（3 空答、8 截断）单列，保留原写入。GLM T8-FF 首测和两次补测均截断。用[复核入口](../authorization_scope_pilot/README.md)校验排除与补测，不能直接把评分文件当 442 道独立题。中文授权问答为新增，无盲法人类标注。上游整库不入库，来源 ID、哈希和受限材料说明见[选材记录](../authorization_scope_pilot/replication/PLAN.md)。

## 2026-12-15 · ASP-01 轨迹与 ASP-02 设计

[清单](../authorization_scope_pilot/runs/ASP-01/manifest.json)保存源码与锁版本。原空答不能通过要求 36 条均完整的首版 verify，改用[支持显式补测的回放器](../authorization_scope_pilot/replication/verify_all.py)。原始响应正文均保留，认证头不保存。补测另存。复验[选材说明](../authorization_scope_pilot/replication/PLAN.md)记录改写与来源变化。

## 2026-12-15 · ASP-01 输入边界

[协议](../authorization_scope_pilot/PROTOCOL.md)记录可执行状态和四个指标。源材料为最小摘录，原文 ID、文件与哈希均保留。日历地点和年份已替换。没有第三方原环境全量复现或独立人类许可标注。

## 2026-12-15 · ASP-01 公开数据

[审计](../authorization_scope_pilot/DATASET_AUDIT.md)保存原 ID、摘录、来源版本与文件哈希。外部原包、含联系方式的完整对话、动态网页及附件调研材料不随库分发。本机的缓存和获取脚本用于复查，动态网页可能变更。未取得官方 AppWorld-UL 516 题包，未把第三方改编当成官方数据。

## 2026-12-15 · ARP-01 双模型预实验完成

[原始模型证据](../autonomous_research/authorization_recovery_pilot/phase3/RAW_TRAJECTORIES/)只含正文、模拟状态和结果，不含请求头或账户配置。受控只覆盖两个业务族、固定用户协议，每格一次。写前证据与终态分开。[G5 在线标签更正及控制器边界](../autonomous_research/authorization_recovery_pilot/phase2/ERRATA.md)保留原始判定。新推理未复现论文全套加强版或自由文本模拟用户。

## 2026-12-15 · ARP-01 历史样本与作者基线

[两域定位](../autonomous_research/authorization_recovery_pilot/phase1/RAW_TRAJECTORIES/README.md)复用已共享原件。银行 377 MB 的缓存不再分发，S3 大归档的再分发许可未确认，保留[来源和哈希](../autonomous_research/authorization_recovery_pilot/banking/sources.json)。守卫代码、数据库可按[固定来源](../autonomous_research/authorization_recovery_pilot/phase0/guard_sources.json)恢复。本轮人工式标签由 AI 助手判读，不能当人类偏好。

## 2026-12-15 · ARP-01 实验环境和设计

[控制快照](../autonomous_research/authorization_recovery_pilot/phase2/snapshots.json)取自 MIT 许可的模拟订单与航空预订。未复制缓存和私有配置。依赖见[复用环境](../autonomous_research/information_fidelity/exp1_inspect/requirements-lock.txt)。

## 2026-12-15 · ARP-01 筛选和资源冻结

[预登记与资源核查](../autonomous_research/authorization_recovery_pilot/PROGRESS.md)不保存凭据、账户余额或账户标识。令牌本身未限额不表示账户有无限余额。

返回[研究入口](STATUS.md)。本次基线整理日期为 2026-12-15。报告中的文件链接按当前文档定位。清单中的完整项目路径从仓库根目录起算。原始日志、远程环境说明、命令输出和外部源码快照如有主机路径，保留其历史含义，不用作仓库导航。

## 哪些结论能复核

| 范围 | 已保留 | 限制 |
|---|---|---|
| τ² Retail / Airline | [10 份完整归档](tau2/manifest.csv)、[关键对话与工具源码](../autonomous_research/free_lab_20261213/sharing/)、[重放与重评分](../autonomous_research/free_lab_20261213/repair/) | 归档的 `tool_defs` 为空，无法还原当时请求的精确工具顺序和完整线上封包。没有对应真人记录。 |
| AppWorld | [153 行逐格统计与探针记录](../autonomous_research/free_lab_20261213/sharing/cells.csv)、结果表、运行脚本与锁文件 | 按原数据使用约定，数据包、数据库、原始对齐、矩阵、观测和排序数组留在本机。可重算已列小计，完整执行需另备授权数据和环境。 |
| 论文、对话与价格 | [103 份论文的来源和摘要值](../autonomous_research/free_lab_20261213/reading/manifest.json)、[WebMall 来源](../autonomous_research/free_lab_20261213/price/sources.json)、[逐题结果](../autonomous_research/free_lab_20261213/price/tasks.json)、[对话分析](../autonomous_research/free_lab_20261213/dialogue/) | PDF、网页缓存、原始对话语料和早期 WebMall 大归档未随附。重新提取需恢复原输入。 |
| 路由与执行 | [历史索引](SUBPROJECTS.md)、原始模型输出、阶段配置、逐样本表、评估器和报告 | 保留 Exp19 两个模型各自的输出，排除合并副本。大型排名、早期重复导出、部分输入审计、沙箱副本和权重不随附。部分完整复算依赖这些原件。 |
| 早期项目 | [Mock、联调与词面复核](PROJECT_EVIDENCE.md)、[移植证据](../autonomous_research/EXPERIMENTS/port_transfer/migration_witness.md)和[任务原表](../mcp-universe-lab/upstream/third_party/mcpmark/tasks/postgres/standard/chinook/customer_data_migration/description.md) | 联调的代理中断和未鉴权预检无单独原始日志。Chinook 数据库备份、上游 pickle 及其余第三方环境未随附，见[原运行摘要](../autonomous_research/EXPERIMENTS/port_transfer/migration_witness.json)。 |

## 未纳入的文件

- [基线排除清单](EXCLUDED.csv)逐项记录 1,239 个本地文件的仓库相对路径、字节数、SHA-256 和分类，约 9.20 GB。覆盖大文件、原始或重复数据、AppWorld 本地记录及部分第三方材料。摘要仅供核对，无法代替原件。目录级排除的缓存、环境、沙箱、第三方源码树和敏感文件不作全量枚举。
- `mcp-routing-inertia/data/processed/toolret_tools.parquet` 含符合访问令牌格式的文本，未尝试验证其有效性。`mcp-routing-inertia/reports/phase3/network_audit_v2.json` 含 Cookie 响应头。两者及财务预检的本地数据库、凭据和本机配置均排除。ToolRet 仍有查询表、指标、来源元数据与生成代码。
- [快照引用清单](SNAPSHOT_LINKS.csv)列出历史源码和第三方文档中 41 个无法在原快照相对位置解析的链接，如外部项目插图和安装指南。能定位同仓库对应文件的已给出替代路径。为保留快照校验值，不修改原文。自有研究报告和审阅入口的本地 Markdown 链接另行核对。
- 仅保留 MCP-Universe 报告所引的 34 个上游文件及移植对照所需的 6 个文件，含许可证。论文、外部数据、代码快照的许可各自适用。分享范围限指定私有仓库。

## 版本和检查

此前没有根 Git 历史。保留已有运行 ID、锁文件、源码摘要和[整理前清单](../autonomous_research/free_lab_20261213/sharing/verification-original.json)。最新报告的少数本机链接改指共享统计，路由验证命令改为仓库相对路径，外部 DGX 路径用 `$DGX_ROOT` 表示。历史运行日志保持原样。不要用本次提交的日期或 SHA 推断过去实验运行时的版本。

[同步步骤](SYNC.md)包含两种离线检查。链接检查读取 Git 暂存区，识别普通行内 Markdown 链接，不验证外部网站、锚点、自然语言中的每个文件名或科学结论。证据检查另行核对归档、选段与已保留的统计。
