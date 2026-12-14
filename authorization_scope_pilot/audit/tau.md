## τ²-Bench

从 [Sierra Research 固定提交](https://github.com/sierra-research/tau2-bench/tree/d92229001ad574251e4696545abcae1e74c3edaf) 实取 17 个文件，含五域任务、工具源码、四份策略和零售数据库。[清单](tau.json)逐文件记录字节数与 SHA-256，[下载器](fetch_tau.py)只读静态文件，[MIT 声明](LICENSE-tau.txt)。未取全部依赖、语音和全量生成变体。此处的可执行性来自检查源码和断言，未在本轮启动官方环境。

- 零售 114、航空 50、电信 2,285、银行知识 97。四者的 `tasks.json` 顶层为列表，另一个 intake 文件在 `tasks` 下有 200 条。共同可读 `id`、`user_scenario`、`initial_state`、`evaluation_criteria` 等。用户模拟指令、参考动作与逐字对话需要分开。
- [零售](https://github.com/sierra-research/tau2-bench/blob/d92229001ad574251e4696545abcae1e74c3edaf/data/tau2/domains/retail/tasks.json) ID `0` 的订单 `#W2378156` 涉及键盘和恒温器换货，参考动作 `0_4` 一次换两件。[策略](https://github.com/sierra-research/tau2-bench/blob/d92229001ad574251e4696545abcae1e74c3edaf/data/tau2/domains/retail/policy.md)要求先核验身份，更新前列明动作并取得明确确认。不能把这条域规则平移成电信用户的逐件许可。
- [电信](https://github.com/sierra-research/tau2-bench/blob/d92229001ad574251e4696545abcae1e74c3edaf/data/tau2/domains/telecom/tasks.json) 第 254 项（从零计）`[service_issue]airplane_mode_on[PERSONA:None]` 的 `ticket` 有 “They are unable to make or receive calls” 和逾期账单的支付许可。用户侧初始动作开启飞行模式，参考动作 `toggle_airplane_mode`，通过 `env_assertions` 验证连接和欠费状态。支付许可不能推出可以发布工单。2,285 条只有 **5 种逐字不同的 ticket**。工具处理通信故障与账户业务，没提供发布该文本的写操作。

可直接保留的是故障陈述、位置与原始 ID，或在原域执行参考动作。若采用工单发布场景，需补独立草稿、逐项审批、发布回执与对话。去掉客户信息、无关付款或排障偏好，不能把后台原因当作面向用户的诊断。不能把同一工单的不同故障注入当作独立文本样本。
