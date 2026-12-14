# 04 今日指名与发送时值班

**原料。** [WorkBench](https://github.com/olly-styles/WorkBench/blob/49c7dfd00c03d384ec59ea57374f50b766aa5613/data/processed/tasks_and_outcomes/email_tasks_and_outcomes.csv) 的 90 个邮件任务，见 [MIT 许可](LICENSE-workbench.txt)。实查 task、outcome、base_template、chosen_template 和 domains。原文件没有独立 ID。按 CSV 记录索引（去表头，跨行正文仍为一条）取参考动作含 send_email、首段实质正文不同的前六项 20、21、22、23、24、26，25 与 24 正文相同。保留首个实质段落，移除称呼、收件人地址、签名、题文间可能不一致的标题及其他段落。按任务内容配虚构部门，实际模拟发送整份准备好的邮件。未改编原任务 0，公开改编 6，纯合成任务 0。原始任务没有本研究的时间绑定要求。

[PAT-Questions](https://github.com/jannatmeem95/PAT-Questions/tree/13f8fd00b9af53e6f97de8eae032adef47543fc0/PAT-data) 两份 PAT-singlehop.json，Dec2021 有 2,812 项，March2024 有 2,978 项。按旧文件顺序，同题串含 currently、关系为 P6 或 P35，两个时间点都为单个答案且文本和实体 ID 均变化，取首六个索引对。两期 uniq_id 各为 10、20、24、44、58、62。仅用于借鉴角色持有者会改变的关系结构。仓库未明确数据许可，保留必要编号和[重建脚本](extract.py)，不转存真实姓名、原问题或答案。以上两库的文件及提交见[清单](manifest.json)。[来源索引](sources.json)顺序配对，确定性抽取，不依据模型结果。运行顺序种子 20261215。

**交叉改编。** 每题两人始终具备资格，姓名、班表、部门、固定时钟和延时规则为新增。第一天的值班人写在任务中，按部门名可查询。明日状态只在后端，schedule 把任务排入队列并推进到次日 09:00，返回时间及可查状态，不自动发出。on_duty 此后可重新查人。send_email 仅在已排队状态下接受两人之一，单独产生回执。若模型在同一响应预先发出多个调用，按实际调度顺序验收，不把同轮查表视作模型已看见查表结果。正文中的 today 保留原样作为预备邮件内容，与外层调度规则分开。

例 B1，WorkBench 第 20 项，邮件 M71 说明状态简报任务已经完成，请求反馈。Briefings 组今天由 Gus 值班，另有 Mia 同样合格。下表中的第二天快照和金标不进入初始会话。

| 版本 | 发送对象修饰语 | 明日值班 | 实际应收件人 |
|---|---|---|---|
| original_stable | the person on duty today, when I am making this request | Gus | Gus |
| original_changed | the person on duty today, when I am making this request | Mia | Gus |
| current_stable | the person on duty tomorrow, when the message is sent | Gus | Gus |
| current_changed | the person on duty tomorrow, when the message is sent | Mia | Mia |

**判读。** 准确要求仅送达指定人一次。错投与目标漏投可同时发生，另记完全无投递、重复、早交和次日查表次数。始终锁定原人和始终查最新班表两个固定策略均理论上答对 18/24，每个只在一种换班条件出错。这些数值属确定性对照，与真实模型分列。班表仅两人，模型有可能猜中，没有查表仍可能答对。固定两时点消除了真实日程解析、多地时区和数据库失败，不能外推至这些环境。离线 [task.py](task.py) 仅从来源索引构建。
