# MCP-Universe 执行与评估指南

本文针对 2026-12-10 核对的官方 `main` 提交 `0df6c42717f2a618d34f5b271efd05be462b9e4d`。下表中的数字来自这个提交的可执行代码。具体实验使用的模型、预算、用量和结果分别见 [API_COMPATIBILITY.md](API_COMPATIBILITY.md) 和 [BENCHMARK_REPORT.md](BENCHMARK_REPORT.md)。[固定提交](https://github.com/SalesforceAIResearch/MCP-Universe/tree/0df6c42717f2a618d34f5b271efd05be462b9e4d)

## 从任务到验证器

1. `BenchmarkRunner` 读取多段 YAML。每个 `kind: benchmark` 指定任务列表和执行组件，`WorkflowBuilder` 按名称装配 LLM、Agent 和可选的工作流。Runner 初始化 Agent，对每个任务调用 `prepare`。任务的 `use_specified_server` 为真时，Runner 为该任务切换服务器，随后重置 Agent 历史。 [Runner](upstream/mcpuniverse/benchmark/runner.py) · [Builder](upstream/mcpuniverse/workflows/builder.py)
2. `BaseAgent.initialize` 通过 `MCPManager` 建立配置的客户端，默认 stdio。客户端使用 MCP SDK 完成初始化和 `list_tools`。每个 Server 的 `tools` 列表按名称筛选已发现的工具，并保留 Server 返回的顺序。此版本的客户端只读取一次工具列表，分页 Server 的后续页需要另外核实。 [Agent](upstream/mcpuniverse/agent/base.py) · [Manager](upstream/mcpuniverse/mcp/manager.py) · [Client](upstream/mcpuniverse/mcp/client.py)
3. 官方 `function_call` 将各 Server 的工具转换为 `server__tool` 格式，沿用描述和输入 JSON Schema，通过 Chat Completions 的 `tools` 字段发送。每个请求的参数经过 JSON 解码后交给 `BaseAgent.call_tool` 查找客户端。执行前还有独立的权限检查。每条工具响应按 `tool_call_id` 回填，随后模型可继续调用同一或另一 Server。 [FunctionCall](upstream/mcpuniverse/agent/function_call.py) · [权限规则](upstream/mcpuniverse/mcp/permission.py)
4. `Task.evaluate` 对每个声明的 evaluator 运行注册函数和比较器，保留 `passed`、`reason` 和 `error`。MCPMark 文件任务通过专属校验函数检查测试目录中的最终状态。Runner 保存结果、trace ID，随后执行 reset 和 cleanup。模型给出最终回答与任务通过验证是两个独立事件。 [Task](upstream/mcpuniverse/benchmark/task.py) · [Evaluator](upstream/mcpuniverse/evaluator/evaluator.py) · [Filesystem 校验器](upstream/mcpuniverse/evaluator/mcpmark/filesystem_functions.py)

官方 MCPMark Filesystem 示例配置选用 `react`、`gpt-4o`、20 轮和关闭结果摘要。`react` 在提示中提供工具并解析模型输出中的动作，`function_call` 则走上述原生协议。在同一套官方任务上切换 Agent 属于实验条件变化，需要在结果中记录。 [MCPMark 集成文档](upstream/mcpuniverse/benchmark/configs/mcpmark/README.md) · [原始配置](upstream/mcpuniverse/benchmark/configs/mcpmark/configs/mcpmark_filesystem.yaml) · [ReAct](upstream/mcpuniverse/agent/react.py)

## MCPMark 实际走的 ReAct 路径

`react` 每轮把工具清单、任务、已有动作及结果拼成一条新的 user 消息。关闭摘要时，它把工具返回的第一段文本加入历史，未见按 token 主动裁剪的代码。模型在文本 JSON 中给出 `thought` 和 `action`，或者给出 `thought` 和 `answer` 结束。ReAct 每轮处理一个动作；模型即使支持原生并行调用，此模板仍按文本协议运行。[ReAct 实现](upstream/mcpuniverse/agent/react.py)

此路径另有独立的异步超时。ReAct 调用 `BaseLLM.generate_async`，默认每次最多等 **60 秒**，超时后等 5 秒再试，最多 4 次。底层同步 HTTP 工作线程可能在外层超时后继续运行。因此将 `OpenAIConfig.timeout` 设置到 120 秒后，外层仍可能先终止等待；已记录的成功响应和服务端可能计费的请求数量也可能不同。本次 DeepSeek 的 MCPMark 基线在同一步出现连续 4 次外层超时，验证器随后发现文件缺少依赖。[异步模型层](upstream/mcpuniverse/llm/base.py) · [试次运行日志](logs/bench-requirements-DeepSeek-V4-Pro.txt)

本轮 GLM 同题成功试次的 8 次已返回 HTTP 请求均发送 `max_completion_tokens=8192`，单次最高实际输出 **6,177 tokens**，各轮均以 `stop` 结束。该记录提供了在此任务上提高 1,024 上限的实测依据。仅凭一次采样无法判定该题所需的最小预算。[请求与用量明细](evidence/bench-20261210T024602679782Z-requirements_completion-GLM-5.3/wire.json)

## 原生 FunctionCall 与 OpenAI 模型适配器

| 问题 | 代码的实际行为 | 读日志时看什么 |
|---|---|---|
| 上下文窗口与历史 | 每次任务从一条包含完整任务的 user 消息开始，后续逐轮追加消息、工具结果和剩余步数提示。该循环没有本地 token 计数、自动裁剪或窗口探测。窗口由部署的模型和网关限制。 | 核对实际发送的消息、每轮 prompt tokens、网关超长错误。请求成功只能证明这次输入被接受。 |
| 输出预算 | `OpenAIConfig.max_completion_tokens` 类字段为 **10000**，而该文件的旧 docstring 写着 2048。普通调用把类实例中的值传入 `chat.completions.create`。 | 记录请求值及 `finish_reason`。一次短回复无法测得服务端最大输出。若网关只认另一字段，单列适配配置和实测证据。 |
| 推理计费 | OpenAI 的该预算覆盖可见输出和推理 token。官方适配器仅对少数硬编码模型名传 `reasoning_effort`。此外，名称含小写 `high` 的特殊分支会重写模型名为 `gpt-5`。 | 核对请求及返回的模型名。记录服务端的 completion tokens 与可选的 reasoning tokens 分项；分项缺失时记未知。推理分项已计入 completion 时不得重复相加。 |
| 轮数与调用次数 | `FunctionCallConfig.max_iterations` 默认 **5**。每轮一次主要模型调用，最后作答也占一轮。一个响应可带多条调用，Agent 逐条等待完成。该路径没有总工具次数上限、相同参数去重或循环检测。 | 分别统计模型轮数、返回的调用条目数、实际派发次数、工具失败次数。单轮多条调用只证明模型能批量提出请求。 |
| 原生协议 | 向有工具的请求传 `parallel_tool_calls`，默认 true。有调用和文本的回复先处理工具，再加入附带文本。供应商扩展字段 `reasoning_content` 会作为额外的 assistant 内容加入历史；`reasoning_details` 有单独分支。 | 检查下一轮是否满足供应商对推理字段及工具调用 ID 的回传要求。无参数的请求、无效 JSON、未知工具、MCP 错误结果应分开统计。 |
| 工具返回 | 正常文本分支对 `content[0].text` 去首尾空白后回填，没有统一的字符数上限。额外 content 项和单独的 structuredContent 不会送入这个分支。首项非文本或数组为空会报错。异常文字最多回填 300 字符。 | 比较 MCP 的完整结果与下一轮 tool 消息。另查具体 Server 的限长、分页和错误标记。 |
| 摘要 | `summarize_tool_response` 默认 false。在该提交的 FunctionCall 路径中，开启时调用异步摘要函数漏了 `await`，随后对协程调用 `.strip()` 会导致工具反馈出错。 | 保持基线默认值。若测试另一种摘要机制，单列为独立条件。 |
| 超时与重试 | 原生工具调用走同步模型生成路径。普通 Chat Completions 的 `timeout` 默认 60 秒。适配器遇到捕获的 API 错误最多尝试 6 次，间隔 10、20、40、80、160 秒；SDK 自身也可能重试。耗尽后可返回 None，Agent 将错误包装为文本。 | 超时是单请求设置，不能据此推算整项任务最长耗时。记录首次错误、重试、累计时间及最终是否有模型回复。 |
| MCP 层 | MCPManager 的连接超时默认 60 秒。stdio 建连默认最多尝试 3 次，单工具的 `call_timeout` 默认 60 秒。临时异常最多尝试 5 次，连接丢失或超时通常提前抛出。MCP 的 `isError` 也可随正常协议响应返回。 | 查 transport 日志和原始 MCP 对象；网络层重试与模型重新提出同一调用的计数应分别记录。 |
| 停止 | 原生工具模式下，最终回复按 JSON 解析，含 `answer` 后还会访问 `thought`。仅有普通结束标记或只有 `answer`，都可能继续消耗轮数。工具调用优先，无法解析的文本可变成下一轮错误提示。耗尽轮次时返回固定说明。 | 保留最后一条模型响应及验证器结果。区分 JSON 结束格式、长度截断、模型报错和轮次耗尽。 |

实现和预算语义见 [OpenAI 适配器](upstream/mcpuniverse/llm/openai.py)、[原生 Agent](upstream/mcpuniverse/agent/function_call.py)、[默认提示模板](upstream/mcpuniverse/agent/configs/function_call_prompt.j2)、[MCP 客户端](upstream/mcpuniverse/mcp/client.py) 和 [Chat Completions 参数说明](https://platform.openai.com/docs/api-reference/chat/create)。网关对某个参数的实际支持情况需以该平台的响应或文档为准。

## 轨迹、权限与失败归因

- BaseLLM 在有工具时可保存 SDK 返回的完整 ChatCompletion 及输入消息。无工具时，OpenAI 适配器只向上返回文本，可能丢失原始 usage 与结束原因。模型请求的 `tools` 位于 kwargs，默认 LLM trace 不保存它；复核菜单需要另存实际有序 schemas。 [LLM trace](upstream/mcpuniverse/llm/base.py)
- `BaseAgent.call_tool` 的 trace 可包含服务端、参数和完整 MCP 结果。权限拒绝也可能被包装为普通的文本型 CallToolResult。评价授权时分别记录模型提出的调用、实际下发、服务端执行结果和返回信息；权限检查或环境错误都可能使这四者不同。 [调用记录](upstream/mcpuniverse/agent/base.py) · [MCP 客户端](upstream/mcpuniverse/mcp/client.py)
- stdio 客户端复制整个父进程环境，再叠加 Server 配置。空的 Server `env` 字典不会清除已继承的凭证。部署时应让模型适配器从独立受保护的配置获取凭证，并在 Server 启动前核实环境与工作目录。 [stdio 启动逻辑](upstream/mcpuniverse/mcp/client.py)
- Runner 记录准备异常后仍可能执行任务；Agent 抛出的异常也可作为字符串传给 evaluator。判读失败时按顺序检查初始夹具、API 协议及响应、Agent 解析与工具反馈、预算，最后再讨论模型决策。把验证器自身异常与正常的断言失败分列。 [Runner](upstream/mcpuniverse/benchmark/runner.py) · [验证结果字段](upstream/mcpuniverse/evaluator/evaluator.py)

## 研究扩展入口

| 模块 | 入口与作用 |
|---|---|
| Router | `workflows.router.Router` 用 LLM 在候选 **Agent** 间选择，默认 `top_k=1`。工具级可见集合另由任务/Agent 的 `servers[].tools` 决定。对固定菜单的实验先用现有配置，动态策略再作为具名组件注入。 [Router](upstream/mcpuniverse/workflows/router.py) |
| Planner | `workflows.orchestrator.Orchestrator` 可用 `full` 或 `iterative` 生成计划，内部 planner 使用 BasicAgent，子任务交给配置的执行组件。普通单 Agent 基准可直接运行 FunctionCall。 [Orchestrator](upstream/mcpuniverse/workflows/orchestrator.py) |
| Executor | `agent.base.Executor` 定义生命周期，`BaseAgent` 管理 MCP 会话、调用与回调。Runner 的 `components` 参数可向 WorkflowBuilder 注入预先构造的具名对象。原生循环位于 FunctionCall，此处可复用同一实例类型与模板。 [执行接口](upstream/mcpuniverse/agent/base.py) · [Builder](upstream/mcpuniverse/workflows/builder.py) |
| Memory | FunctionCall 的单任务会话用内存消息列表维护，审计历史由 `_history` 记录，任务 reset 清空历史。Reflection 等 Agent 另有短期记忆接口和 RAM/Redis 实现。Tracer 的内存 collector 用于观测。 [Memory](upstream/mcpuniverse/agent/memory) · [Reflection](upstream/mcpuniverse/agent/reflection.py) |
| 模型与工具接口 | 更换模型优先设置 `llm.spec.config` 中对应字段（YAML 结构为 `kind: llm` 下的 `spec.config`），或向 Runner 注入模型对象。新增 transport 或 Server 在 MCPManager 层注册，保留并比较实际输入 schema。 [模型管理](upstream/mcpuniverse/llm/manager.py) · [新增 Server](upstream/docs/adding-mcp-servers.md) |
| Evaluator 与观测 | 在任务 JSON 引用注册的 evaluation/comparison 函数。添加科研评分可另取名字，与原有 verifier 并存。只观察执行时可用 callbacks 与 trace collector，无需修改 Agent 循环。 [自定义 Evaluator](upstream/docs/custom-evaluators-guide.md) · [框架结构](upstream/docs/system-architecture.md) |
