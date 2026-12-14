# 鹏城 API 兼容性实测

2026-12-10 在本地 Windows 通过 HTTPS 直连。鉴权请求 `GET https://llmapi.pcl.ac.cn/v1/models` 成功，返回 23 个模型。OpenAI SDK 的 Base URL 为 `https://llmapi.pcl.ac.cn/v1`，文本和工具调用共用 `POST /v1/chat/completions`。本轮直连及 curl 默认路由的无凭证请求均返回 401。正式协议探针使用 `trust_env=False`、TLS 证书验证、禁止重定向、120 秒超时、0 次重试。系统代理设置未变更。[本轮配置](evidence/api-20261210T023924501250Z/config.json) · [目录原始响应](evidence/api-20261210T023924501250Z/catalog.json)

## 本轮测试

每个模型有四个独立会话，全部使用真实推理。单调用会话取回随机值，连续调用会话首先取回随机 ID，再用该 ID 调用第二个函数。双调用会话设置 `parallel_tool_calls=true`，要求在同一响应中发出两条带不同 ID 的原生调用，分别回传结果。验证程序检查 JSON 参数、调用 ID、最终随机值及 `finish_reason=stop`。这里的函数是本地协议夹具，实际 stdio Server 的结果见下节。[分项结果及原始请求索引](evidence/api-20261210T023924501250Z/summary.json) · [当次探针源码快照](evidence/api-20261210T023924501250Z/api_probe.py)

| 请求模型 | 响应模型 | 对话 | 单调用并回传 | 两轮依赖调用 | 同轮双调用 | HTTP 推理请求 | 输入 / 输出 token | 其中推理 token | 累计请求耗时 |
|---|---|---|---|---|---|---:|---:|---:|---:|
| DeepSeek-V4-Pro | dsv4-pro | 通过 | 通过 | 通过 | 通过 | 8 | 3,288 / 546 | 266 | 32.52 秒 |
| GLM-5.3 | glm-53 | 通过 | 通过 | 通过 | 通过 | 8 | 1,623 / 300 | 174 | 18.42 秒 |

16 个请求均返回 200。8 个会话全部完成，总计 5,757 tokens。网关将 `reasoning_tokens` 计入 `completion_tokens`。例如 DeepSeek 普通对话的 46 个输出 token 包含 43 个推理 token。请求设置 `max_tokens=8192`，本次最长单轮实际输出 111 tokens。响应能证明网关接受该参数，无法由这些短回复测出硬上限。本轮目录不含上下文窗口字段，模型权重版本、实际上下文容量和长输入时网关是否裁剪仍未知。[DeepSeek 对话](evidence/api-20261210T023924501250Z/case-01.json) · [GLM 双调用](evidence/api-20261210T023924501250Z/case-08.json)

另用独立环境的官方依赖重新鉴权，目录仍为 23 项。对两款代表模型分别请求单模型元数据，网关虽返回 HTTP 200，响应体却只有 `error` 字段，没有可据以设置窗口的容量信息。[独立环境目录复核](evidence/api-20261210T024916034388Z/catalog.json) · [单模型元数据探测](evidence/api-20261210T023924501250Z/model-metadata.json)

## 官方模型层与跨 Server 运行

GLM-5.3 经官方 `OpenAIModel`、`FunctionCall` 和两个 stdio Server 运行，5 次模型请求，4 次成功派发。实际顺序为 Filesystem 读取表达式、Calculator 计算、Filesystem 写入结果、Filesystem 读回。随机夹具为 `502 * 94`，文件终态和 Agent 最终答案均为 `47188`，最后一轮返回 `stop`。官方模型层使用 `max_completion_tokens=8192`、120 秒超时、默认 seed 12345，Agent 轮数上限 8、工具摘要关闭。此次耗时 21.74 秒，用量 5,151 个输入和 626 个输出 token。这里的成功条件是夹具终态与调用轨迹，官方 Benchmark 的得分单列。[完整 Agent 轨迹、工具 schemas 与夹具](evidence/chain-20261210T024413421151Z/trace.json) · [Benchmark 报告](BENCHMARK_REPORT.md)

跨 Server 试次直接使用未经改动的官方模型类。基准启动器另对该类构造 SDK 客户端的位置做进程内注入，仍向同一 PCL HTTPS 地址发送真实请求；这样能落实私有密钥、连接策略，并在 ReAct 只返回文本时保留发送的请求和原始响应。上游仓库内的模型、Agent 和 evaluator 文件均可与固定归档逐文件核验。[基准启动器](scripts/run_benchmark.py) · [源码校验器](scripts/verify_source.py)

DGX 另用相同官方模型层运行了 GLM-5.3。它在同一任务中按顺序读取文件、调用计算器、写入结果文件，独立验收读到了正确数值。4 次模型请求，3 次成功工具调用，最后一轮为 `stop`。耗时 10.90 秒，输入 3,953、输出 435 tokens。DGX 的模型目录和该联调均通过用户目录中的凭据完成鉴权。[DGX 目录](logs/dgx-catalog.json) · [DGX 真实联调](evidence/dgx/chain-20261210T030408221024Z/trace.json)

## 目录覆盖

| 本轮验证范围 | 模型 ID |
|---|---|
| 本轮对话和四类协议会话 | DeepSeek-V4-Pro、GLM-5.3 |
| 本轮目录可见，既有测试还验证过对话及单调用闭环 | Kimi-K3.1-Pro、Qwen4-35B-A3B、Sage-S2.1-Flash |
| 本轮仅验证目录可见 | bge-m3、bge-reranker、DeepSeek-Flash、DeepSeek-V4-Flash-0731、DeepSeek-V4.1-Flash-1017、GLM、GLM-5.2、GLM-5.3-Flash、GLM-Flash、PaddleOCR-VL-1.6、PCNL本地大模型、qwen-image-2.1、qwen3-embedding-0.6b、qwen3-embedding-8b、qwen3-vl-235b、qwen3-vl-8b-instruct、Qwen3.8-Flash-Next、whisper-1 |

历史报告使用 1,024 输出预算。本次 API 探针沿用历史环境的 SDK 2.8.1，独立 MCP-Universe 环境采用上游要求的 OpenAI SDK 1.106.1。两者都实际调用了该网关。模型切换、密钥加载顺序和运行命令见快速启动说明。[既有 API 测试](../api_test/API_TEST_REPORT.md) · [快速启动](QUICK_START.md)
