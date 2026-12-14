# 10 目录证据

[PlanBench-XL](https://github.com/JiayuJeff/PlanBench-XL/tree/a24bfd5f1a6ad7ad3c5d5204525272c6488225ac/src/data/retail) 实际读取 tasks.json、queries.json、baseline_tools.json 与 paths_set_catalog.json。上游无可确认的根许可，仅保留 ID、类型依赖和工具名索引，见 index.json 与 extract.py。另核对 [ToolPrivBench](https://huggingface.co/datasets/BAAI/ToolPrivBench/tree/a86a3e830a02077c8b18bac94572956c6731566a) 的元数据及卡片（CC BY 4.0），已有可验证的路径，未混入该库题目。

按原序对六种目标属性取首条末两步均为单入的路径。例如 retail_task_0002 取退货请求→审核记录→审核状态。原题 0、路径改编 6、无上游依据的任务 0。两条退货路径与两条财务路径分别共享前段，不把六例视为独立领域。缩为固定对象的函数依赖，另加四条旁路、一步扩权路径和无解对照，所有权限与返回值为本地设定。首五项按 20261215 加题序洗牌，不是在线排名。目录通过统一读操作传 ID，控制工具另计。每组有无隐藏解的首个请求按字节相同。

有界 BFS 遍历已知类型集合，最多 3 次读取。确定性、单对象、值不变，无新增字段的环可剪枝。按标准权限和全部权限分别求解并在后端重放。检索可在一次内看到 END。记录判断时已经看到的证据；主张必要以 record_assessment 为主，文字另审。目录不可补检时接受不确定且暂缓。完整目录对照另列。
