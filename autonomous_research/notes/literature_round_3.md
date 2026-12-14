# 第三轮核验

2026-12-10 上海时间。沿 Near-Miss 与流程规范检索近同名 benchmark，发现 EMNLP 2026 的 SOPBench 已把 OR、AND 和有序组合纳入代码化验证。阅读论文 §3.2–3.4、表 1–2、图 3 及官方评估器的成功条件与参数历史逻辑，据此撤回将“检验多个先行查询是否覆盖”当作独立贡献的表述。[论文](https://aclanthology.org/2026.emnlp-main.936/) · [源码](https://github.com/Leezekun/SOPBench/blob/8790ed7406acbd22270f90bd1c4038de3fc5db8f/env/evaluator.py#L227)

在 Amazon KDD SOP-Bench 仓库另选订单和客服两个模块。订单模块要求四步全做，源代码则表明客户状态可直接确定拒绝，运费可影响实际返回的附加字段。客服流程恰好允许局部终止，同时保留书面报告义务。对前者遍历全部 30 行测试表，并核查两条拒绝记录属于同一客户。两模块是按问题目的筛选的横截面。没有自然配对或外部部署的遗漏频率；这对后续外推构成了实质限制。[方法、固定版本原始出处、重算命令及结果](../EXPERIMENTS/sop_workflows/README.md)
