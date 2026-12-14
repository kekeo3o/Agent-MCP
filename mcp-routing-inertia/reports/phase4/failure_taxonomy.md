# 失败证据分类

每协议50条正式试验，包含10个相同任务的5种菜单条件；不是150个独立任务。多标签可重叠。标签表示日志观察，不能直接解释为最终失败的充分原因。

- `protocol_error`：协议/解析。
- `tool_schema_path_error`：参数、Schema或路径。
- `repetition_pattern`：重复调用模式。
- `task_stop_or_omission`：停止或目标遗漏。
- `content_fidelity`：内容保真。
- `budget_pressure`：预算压力。
- `candidate_absence_observed`：实际菜单缺失观察。
- `infrastructure`：基础设施异常。
- `unknown_final_cause`：最终因果归因未知。

confirmed 表示事件有原始日志直接支持；likely 是证据支持但仍需核查的解释；unknown 表示缺少因果判定依据。重复调用可能是合法重试；达到输出上限不等于导致失败；调用未知工具不自动等于 Router 漏掉必要工具。

首个阻塞字段取首个明确协议、工具错误、菜单缺失或环境异常事件；无法找到时保留 unknown。