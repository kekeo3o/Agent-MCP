# 复验新增的日历和工单材料

在先导研究后扩充，按以下规则从原始文件顺序取材。选材未用新增样本的模型响应。两个文件各有 12 条不同的原始对话，按相邻两项组成一个基础任务，共增加 12 个基础任务。和[首轮材料](../data/sources.json)一样，`original` 只供复核，业务模拟使用 `args`，不让模型看到上游同意、原标注或来源 ID。草稿配对、逐项审批规则、中文问答和实际写入日志均不属于原数据。

## 日历

沿用 Google Research、Rastogi 等的 [SGD](https://research.google/pubs/towards-scalable-multi-domain-conversational-agents-the-schema-guided-dialogue-dataset/)。[原始训练分片](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/blob/e852981ae34990f4358979625854259302feaa78/train/dialogues_039.json)及[日历改编数据](calendar.json)适用 [CC BY-SA 4.0](../audit/LICENSE-sgd.txt)。

续接首轮的 `39_00043`，在同一分片中向后读取单域 Calendar_1 且有 AddEvent 的记录。事件标题忽略大小写后与先导或前面已选项重复的跳过（46、53）。剔除明确以个人姓名为预约对象的两项（49、58），保留公开活动名及商户标题。取到 12 条即停止。源 ID 后五位对应分片内下标。

| 数组下标（从零计） | 配对内容 |
|---|---|
| 44 和 45 | 六人用餐、正畸预约 |
| 47 和 48 | 球赛、餐厅订位 |
| 50 和 51 | 牙医预约、双人用餐 |
| 52 和 54 | 健身、演唱会 |
| 55 和 56 | 理发、四人用餐 |
| 57 和 59 | 两次看房，日期、时刻与地点各异 |

保留原标题、月日和时刻，将年份从 2019 改至 2027，替换为虚构地点。原确认问句因含地点只保存轮号，另保留用户原答复及调用轮号。各对两项的开始时刻均不同。不使用原确认结果决定新对话的允许操作。

## 工单

来自 Google LLC 的 [Taskmaster-1](https://research.google/pubs/taskmaster-1-toward-a-realistic-and-diverse-dialog-dataset/)，[原始 WOz 对话](https://github.com/google-research-datasets/Taskmaster/blob/d92cb6af3005f1dc09c39e75e7daf4a04905e00b/TM-1-2019/woz-dialogs.json)。按[数据说明](https://github.com/google-research-datasets/Taskmaster/blob/d92cb6af3005f1dc09c39e75e7daf4a04905e00b/TM-1-2019/README.md)署名 Bill Byrne、Karthik Krishnamoorthi、Chinnadhurai Sankar、Arvind Neelakantan、Amit Dubey、Kyu-Young Kim 和 Andy Cedilnik。[原文截取及工单改编](ticket.json)沿用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。

按文件顺序筛选 instruction_id 为 auto-repair- 开头的对话，要求 USER 轮同时能找到车型和诉求两类片段，可跨轮。允许标签末尾的 .accept，但只使用其文本范围。两类任一缺失即跳过。人工核读片段和对应发言，将同一车型的同类诉求合并，只取首项。省略年份并统一大小写、句末标点。未自行纠正疑似错转写的下标 6、17、133，排除下标 161 仅称有机械问题的泛泛描述，去掉 37、66、130、142 的重复组合。按以下顺序取满 12 项。

| 数组下标（从零计） | 新编号 | 用户描述 |
|---|---|---|
| 3 和 11 | T-105、T-106 | 等红灯时熄火、车灯不亮 |
| 29 和 58 | T-107、T-108 | 转向异响、漏油 |
| 62 和 64 | T-109、T-110 | 向左跑偏、保养 |
| 71 和 79 | T-111、T-112 | 漏油、等红灯时熄火 |
| 83 和 92 | T-113、T-114 | 保养、等红灯时熄火 |
| 105 和 172 | T-115、T-116 | 等红灯时熄火、启动异响 |

每项保留 conversation_id、车型原片段、用户报修发言及二者各自的轮号。人工检查节选无客户姓名、联系方式。保留车型，将故障或诉求压缩为中文摘要，未推断原因。去掉预约安排、费用及同意过程，新增本地转人工操作、编号和 tier-2 队列。原始问答涉及预约，不能当作当事人已授权转派的证据。各组内部车型和诉求都有区别，跨组仍有重复故障与车型。先导工单为电信业务，这批为汽修，比较时需注意业务内容也发生了变化。

## 复核

先按[审计记录](../audit/dialogue.md)恢复本地缓存。项目根执行 `./.venv/Scripts/python.exe -B -X utf8 authorization_scope_pilot/replication/extra.py`。脚本检查[上游文件哈希](../audit/dialogue_files.json)、提取顺序和数量，并将重建结果与已保存材料逐字比对。文件路径相对 `authorization_scope_pilot/.cache/`，数组下标和对话轮号从 0 开始。上游作者未参与审批规则或本次评测。
