# 公开真实 Agent 轨迹的补充核查

查阅逐题运行结果前固定来源。主范围为适配器 README 指定的 Harbor parity experiment 的 400 道、三个 trial、Claude Code 2.1.80 与 Claude Haiku 4.5。先核查上述发布实验的 fork 端 18 个冻结 ID，再对同一次发布中全部可访问的 fork 端收集记录汇总实例数。所有困难和成功均计入可观察分母，数据缺失不作零。Harbor 端若只有输出文件或成功标志，只作为另外一条观测，不能当作 fork 曾采用错名回退的记录。

固定入口为 parity fork 提交 e5e9b0a757a53bec6a5bb693258e1f909be34898、适配器指定 Hugging Face 讨论 160 和数据集主分支版本 9e2aebde419579e58d7183136184b0071faac3a3。此前发布的讨论 106 若可访问只作历史补充，独立计数。保留 release commit、目录清单、逐题/运行级别、日志完整性；只接受收集器 `success_alt_name` 或可把 Agent 实际产物名与收集证据配对的完整材料。不能仅凭终态分数推断。

目录元数据显示 Harbor 端三个运行的冻结题共有 54 个目录，含 verifier 输出和 artifacts manifest。读取该组逐题评分前固定二级策略。先对全 54 次检查实际 verifier 是否报告要求的输出路径不存在、是否有独立可用的产物字节。若缺少指定文件，再检查该自然轨迹能否证明确实保存了另名文件及其内容。仅有 Shell 或 Python 字符串的输出名称不算已写入。即便 Harbor 有另名文件，也不能反推 fork 是否观察过相同事件。
