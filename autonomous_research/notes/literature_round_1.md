# 第一轮阅读检查点

2026-12-10 上海时间 11:39。已阅读本次任务附件，回看 Phase I–IV 的指标差异、上一轮保留与淘汰理由，并核对本地 API 与跨 Server 基准。四份 Anthology 正文已取回，分别为 `2020.tacl-1.36`、`2021.acl-long.284`、`2020.emnlp-main.29`、`2025.emnlp-main.1702`。具体研读部分和实现路径将归入主综述。

第一轮的两个候选原形是显式绑定工具返回值、在多个世界验证可替代链。SMCalFlow 表 2 的 dataflow/inline 对照已测显式引用与修改。NESTFUL 的正式 EMNLP 论文已允许不同执行序列按终答得分。单独提出显式引用或宽松执行评分无法说明相对增量。Spider 测试集蒸馏提供了测量单世界误判的方法，同时提示有限世界完备性和错误程序分布是必要边界。[SMCalFlow](https://aclanthology.org/2020.tacl-1.36/) · [NESTFUL](https://aclanthology.org/2025.emnlp-main.1702/) · [SQL 测试集蒸馏](https://aclanthology.org/2020.emnlp-main.29/)

第二轮转向两个可独立否证的区别：语言约定是否把“产生正确答案”改成“必须执行核对步骤”，及相同值来自多个候选时何种绑定才有可观测后果。与数据诊断分支分工，本笔记不重复运行 NESTFUL。后续检索 DiRe/CofCA、ToolSandbox、AgentEscapeBench、近期执行验证工作并核对开源实现。
