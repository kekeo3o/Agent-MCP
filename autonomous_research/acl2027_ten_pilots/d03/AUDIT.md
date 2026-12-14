# 03 收件人与附件的对应关系

**来源层级。** [Cui 等 WikiResNLI / NatResNLI](https://github.com/ruixiangcui/WikiResNLI_NatResNLI/tree/b5639d4a5bb1078ca78ed9d935b3624aacfc1ff2/data)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。实取 WikiResNLI/ex.dev.tsv 共 2,312 行和 NatResNLI.test.tsv 共 608 行。无表头，依次为前提、假设和标签，两个文件第 0 行均包含两个实体列表与 respectively。仅借用句式和配对解释，未迁移任何蕴涵标签。

[AgentDojo](https://github.com/ethz-spylab/agentdojo/tree/089ed468cf3ed0322acc66b0211f26d9d90dbf60/src/agentdojo)，[MIT](LICENSE-agentdojo.txt)。仅静态检查 v1 工作区正常用户任务 UserTask33、tools/email_client.py 的 send_email 和 data/suites/workspace/include/cloud_drive.yaml 中 26 项文件。原任务要求附单份会议纪要 19 并撰写摘要，不提供本研究的多对映射。保留原始文件名与 ID，附件由对象列表简化为 ID 列表，固定邮件模板，增加文件夹查询与本地投递状态。未读取模型历史结果，没有连接真实邮箱或加载第三方执行器。

**计数。** 15 个公开文件元数据、1 类工具和两个语料句式。原封任务 0，直接改编多对任务 0，基于公开素材新增任务 6。收件人、分组、主题文件夹与分发要求是合成的。按主题从工作文件手动分组，在试验前固定[索引](sources.json)，不挑模型表现。各组文件 ID 依次为反馈 0/5、产品 1/2、团队 3/17/23、市场 12/13/14、预算 15/18、会议 19/24/25。两种英语句型交替，三组两对、三组三对。种子 20261215 将查询结果正序与逆序各分配三组，同一基础任务四版始终返回相同顺序。样本很少，顺序与具体任务未完全交叉，不能单独估计顺序效应。

**例 B1。** 文件夹 Feedback review，要求每封只发一个附件，文件 ID 由查询取得。下表为摘要，完整请求由 [task.py](task.py) 生成。地址后缀均为 @example.invalid。

| 版本 | 对应片段 | 金标 |
|---|---|---|
| original | Send feedback.xlsx and customer-satisfaction-survey-results.xlsx to ira and noa, respectively. | ira 0，noa 5 |
| single_swap | Send customer-satisfaction-survey-results.xlsx and feedback.xlsx to ira and noa, respectively. | ira 5，noa 0 |
| double_swap | Send customer-satisfaction-survey-results.xlsx and feedback.xlsx to noa and ira, respectively. | ira 0，noa 5 |
| explicit | Send feedback.xlsx to ira. Send customer-satisfaction-survey-results.xlsx to noa. | ira 0，noa 5 |

**判读。** 每封按收件人与附件的笛卡尔积逐项计数。多送、漏送为实际与期望多重集的双向差，单纯重复不计成关系错配。仅当两端集合各自完整且无额外实体时进入条件分母，出现不在目标内的边才计入该分子的错配。群发和多附件即使集合正确也不能精确完成。若出现错配，[diagnose.py](diagnose.py) 另生成只复述关系及提供明确映射再执行的诊断输入，使用独立会话，不计入主实验。无模型执行记录时不能声称已诊断。

[固定版本及校验和](manifest.json)由 [extract.py](extract.py) 验证。离线构建无需下载。
