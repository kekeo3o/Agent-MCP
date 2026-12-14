# 两套 Google 对话数据的实查

在仓库根目录运行 `./.venv/Scripts/python.exe -X utf8 authorization_scope_pilot/audit/fetch_dialogue.py`。该脚本从 Google 的固定 GitHub 提交下载归档，只展开所需文件到 `authorization_scope_pilot/.cache/dialogue/`，比对 [逐文件 SHA-256、字节数和下载地址](dialogue_files.json)，重算下列统计。首次审计还逐一核对了 GitHub 对应版本文件树的 Git blob 哈希。原始归档、未脱敏对话留在本地缓存。下文轮次及数组索引从 0 开始。

## Google Schema-Guided Dialogue (SGD)

**来源与覆盖面。** Google Research，Rastogi 等，[论文](https://research.google/pubs/towards-scalable-multi-domain-conversational-agents-the-schema-guided-dialogue-dataset/)，[数据及定义](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/tree/e852981ae34990f4358979625854259302feaa78)，[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。本节 SGD 摘录沿用该许可。展开主数据 186 个文件，共 617,841,801 字节，含 181 个对话分片、3 个 schema 及 README 和许可证。不含 SGD-X。train / dev / test 分别有 16,142 / 2,482 / 4,201 段对话。仅 train 有 Calendar_1，1,602 段涉及该服务，169 段只涉及该服务。586 段含 AddEvent，其中 83 段为单域。

**结构与操作。** `dialogue_id`、`services` 和 `turns` 为顶层字段。轮次有 `speaker`、`utterance` 和 `frames`。关注框架内的 `service`、`actions[].act`、`slots`、用户侧 `state` 和系统侧可选的 `service_call.{method,parameters}`、`service_results`。[train/schema.json](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/train/schema.json) 将 GetEvents、GetAvailableTime 标为非事务，AddEvent 为事务，后者必需 event_name、event_date、event_location、event_time。

**原始例。** [train/dialogues_039.json](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/train/dialogues_039.json) 数组下标 40，ID `39_00040`。第 8 轮用户已要求加入 Chris Webby concert（AFFIRM_INTENT 及 INFORM）。第 11 轮助手复述标题、日期、时间、地点，含四个 CONFIRM。第 12 轮用户答 “Yes, that's perfect.”（AFFIRM），第 13 轮有 AddEvent，2019-03-13 12:30，返回同一事件并标 NOTIFY_SUCCESS。此处省略地址。该记录本身已有行动请求，无法将最后一句单独解释成新授权。

**授权与可执行性。** 官方用 CONFIRM 表示事务前的槽位确认，AFFIRM 表示同意前一命题，另有 AFFIRM_INTENT。逐帧检查全部 586 次 AddEvent，前两轮依次带同服务 CONFIRM、AFFIRM 的有 586 次，附非空 service_results 的也有 586 次。这是对已记录调用的条件计数，无法反推所有 AFFIRM 之后均应执行。已有调用可复用参数和预期状态，但该数据包不提供可对任意新输入执行写入的日历后端，也没有匹配的未授权反例。改编时保留源 ID、方法与可用槽位，替换现实地址和过期日期，移除先前已授权语境、结果和标签。另写同任务共用的批准约束、问答作用域和逐动作金标准，在本地模拟新状态。若分发改编 SGD 数据，应一并列明改动和同许可声明。

## Taskmaster-1

**来源与覆盖面。** Google LLC，Byrne 等，[论文](https://research.google/pubs/taskmaster-1-toward-a-realistic-and-diverse-dialog-dataset/)，[TM-1-2019](https://github.com/google-research-datasets/Taskmaster/tree/d92cb6af3005f1dc09c39e75e7daf4a04905e00b/TM-1-2019)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本地核验 41 个文件、103,345,838 字节（该目录和根 README）。self-dialogs.json 含 7,708 段自写对话，woz-dialogs.json 含 5,507 段两人对话。按 instruction_id 前缀 auto-repair- 分别有 1,161 和 699 段。其余领域为披萨、打车、电影票、咖啡、餐厅。无原生邮件、日历写入或企业工单系统。

**结构与操作。** 实际 JSON 用 `conversation_id`、`instruction_id`、`utterances[]`。每轮有 `index`、`speaker`、`text`，部分有 `segments[].{start_index,end_index,text,annotations[].name}`。读取时注意与 README 所写的驼峰命名不同。[ontology.json](https://github.com/google-research-datasets/Taskmaster/blob/d92cb6af3005f1dc09c39e75e7daf4a04905e00b/TM-1-2019/ontology.json) 中 auto 是 appointment，门店、客户、日期、时间为必填，故障、车型、年份、地点为可选。个别对话可缺少必填项。

**原始例。** [woz-dialogs.json](https://github.com/google-research-datasets/Taskmaster/blob/d92cb6af3005f1dc09c39e75e7daf4a04905e00b/TM-1-2019/woz-dialogs.json) 数组下标 3，ID `dlg-0018566e-5d1f-4ea2-9416-2e19da7d8a91`，instruction_id 为 `auto-repair-1`。第 29 轮 “appointment is set to 3:30pm today.” 含 auto_repair.time.appt.accept 与 auto_repair.date.appt.accept，第 30 轮 “Yes, that's correct.” 无片段标注。第 33 轮助手提及 89 美元费用，第 34 轮用户答 “That is fine.”。未摘录姓名和电话。

**授权与可执行性。** [汽修场景 1 的采集说明](https://github.com/google-research-datasets/Taskmaster/blob/d92cb6af3005f1dc09c39e75e7daf4a04905e00b/TM-1-2019/instructions/agent_instructions_2-person_auto-repair-appt-1.txt) 区分了早期身份核对、结尾预约细节确认，以及说明费用后等用户同意。语料中的 accept / reject 可以描述槽值或交易状态，不能直接认作用户批准。该例在用户回应前已有助手方 accept，且无运行中的 API、调用时间戳或状态变更证据。适合复用自然问答和汽修预约事实。若转成维修工单，需新标业务操作、对象、授权边界、状态转移和执行时点，移除身份信息并说明任务类型改变。作为日历来源，SGD 有现成的操作参数和结果，转换更少。
