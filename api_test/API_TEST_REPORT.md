# 鹏城实验室大模型 API 实测报告

2026-12-10 08:55（北京时间），该密钥通过模型目录接口看到了 **23 个模型 ID**。从中选取 5 个通用对话模型，每个各做一次普通对话和一次完整工具调用。**5 个模型都答对了算术题、返回了合法的原生 `tool_calls`，并在工具结果回传后答出了正确的随机取件码。** 15 次推理请求全部返回 HTTP 200，共消耗 **3,844 tokens**（输入 3,116，输出 728）。[运行配置](runs/20261210T005527797405Z/run.json) · [鉴权模型目录快照](runs/20261210T005527797405Z/catalog.json)

## 哪些模型适合后续 Agent/MCP 实验

| 请求使用的模型 ID | 对话答案 | 原生工具调用 | 读回取件码 | 工具闭环耗时¹ | 三次请求总 tokens |
|---|---|---|---|---:|---:|
| `Qwen4-35B-A3B` | 5，带附加文字 | 通过 | 通过 | 1.20 s | 612 |
| `Sage-S2.1-Flash` | 5 | 通过 | 通过 | 2.24 s | 653 |
| `GLM-5.3` | 5 | 通过 | 通过 | 3.35 s | 618 |
| `DeepSeek-V4-Pro` | 5 | 通过 | 通过 | 4.77 s | 1,149 |
| `Kimi-K3.1-Pro` | 5 | 通过 | 通过 | 6.59 s | 812 |

¹ 闭环耗时为请求工具和回传结果两次非流式 HTTP 往返耗时之和。每个数值来自一次观测，受当时的网络、网关和服务负载影响。

- **调试工具路由优先用 `Qwen4-35B-A3B`。** 本轮闭环耗时最短。它在普通对话中给出了正确答案，但没有遵守“只返回数字”的格式；工具轮的 `content` 还出现了 `</think>`。控制器可以直接读取结构化的 `message.tool_calls`，即使同一消息也有文本。
- **需要纯文本精确匹配时，优先考虑 `DeepSeek-V4-Pro` 和 `Kimi-K3.1-Pro`。** 两者的普通回答都只有数字，工具结果回传后的最终回答也只有取件码。它们适合作为跨家族对照。若希望增加一个本轮 Token 用量较低的对照，可选 `GLM-5.3`，三步共 618 tokens。
- **延迟敏感的补充对照可用 `Sage-S2.1-Flash`。** 它成功完成了同一工具任务，闭环为 2.24 秒。以上建议依据单工具接口联调；多工具选择、历史路由、授权判断和长期稳定性仍待专门实验。

## 接口与 SDK 兼容性

| 配置或操作 | 本轮验证结果 |
|---|---|
| OpenAI SDK Base URL | `https://llmapi.pcl.ac.cn/v1` |
| 认证 | HTTPS，请求头 `Authorization: Bearer <PCL_API_KEY>` |
| 模型目录 | `GET /v1/models`，SDK 调用 `client.models.list()`，从 `data[].id` 取请求标识 |
| 文本与工具接口 | `POST /v1/chat/completions`，SDK 调用 `client.chat.completions.create(...)`，JSON 传入 `model`、`messages`，工具轮加入 `tools` |
| 原生工具协议 | 检查 `choices[0].message.tool_calls`，向消息历史追加助手的工具调用，再追加带相同 `tool_call_id` 的 `role="tool"` 消息 |
| 已验证环境 | Python 3.11.14、`openai==2.8.1`、`httpx==0.29.0`；使用非流式 Chat Completions |

平台公开配置列出的服务地址与实测一致，网关文档描述了相同的 Chat Completions 工具协议。本机通过默认代理访问时发生连接中断（WinError 10053）。使用直连、保留 HTTPS 证书校验后，请求成功。未带密钥的模型目录请求返回预期的 HTTP 401；正式运行带密钥的同一接口返回 HTTP 200，耗时 552 ms。[平台公开配置](https://llmapi.pcl.ac.cn/api/status) · [网关协议文档](https://doc.newapi.pro/en/api/openai-chat/)

## 当前密钥可见的完整模型目录

表中保留平台返回的大小写。前述 5 个 ID 已验证能完成推理；其余 18 个仅确认目录可见。选型依据是覆盖不同家族，并优先取有具体版本或 Pro 标识的通用型号。显式标为本地的 PCNL 型号未核实部署位置，本轮跳过；专用模型只做目录记录。[原始目录与家族分组](runs/20261210T005527797405Z/catalog.json)

| 家族 | 数量 | 模型 ID |
|---|---:|---|
| DeepSeek | 4 | `DeepSeek-Flash`、`DeepSeek-V4-Flash-0731`、`DeepSeek-V4-Pro`、`DeepSeek-V4.1-Flash-1017` |
| Qwen | 7 | `qwen-image-2.1`、`qwen3-embedding-0.6b`、`qwen3-embedding-8b`、`qwen3-vl-235b`、`qwen3-vl-8b-instruct`、`Qwen3.8-Flash-Next`、`Qwen4-35B-A3B` |
| Kimi | 1 | `Kimi-K3.1-Pro` |
| GLM | 5 | `GLM`、`GLM-5.2`、`GLM-5.3`、`GLM-5.3-Flash`、`GLM-Flash` |
| Sage | 1 | `Sage-S2.1-Flash` |
| PCNL | 1 | `PCNL本地大模型` |
| BGE | 2 | `bge-m3`、`bge-reranker` |
| PaddleOCR | 1 | `PaddleOCR-VL-1.6` |
| Whisper | 1 | `whisper-1` |

## 分阶段观测

三个阶段依次是普通对话、请求工具、回传工具结果后生成最终答复。每格显示**完整响应耗时（秒） / 该次请求总 tokens**。最后一列汇总三次请求的输入和输出。模型链接打开对应的原始脱敏记录，其中保留各步的输入输出 Token 明细、HTTP 状态、停止原因、完整工具定义、参数和工具结果。

| 请求模型 | 响应中的 `model` | 普通对话 | 请求工具 | 回传结果 | 总输入 / 总输出 |
|---|---|---:|---:|---:|---:|
| [DeepSeek-V4-Pro](runs/20261210T005527797405Z/model_01.json) | `dsv4-pro` | 2.425 / 152 | 3.295 / 478 | 1.480 / 519 | 990 / 159 |
| [Qwen4-35B-A3B](runs/20261210T005527797405Z/model_02.json) | `qwen4-35b-a3b` | 0.475 / 52 | 0.616 / 248 | 0.583 / 312 | 540 / 72 |
| [Kimi-K3.1-Pro](runs/20261210T005527797405Z/model_03.json) | `kimi-k3.1-pro` | 2.549 / 137 | 4.203 / 301 | 2.387 / 374 | 637 / 175 |
| [GLM-5.3](runs/20261210T005527797405Z/model_04.json) | `glm-53` | 4.911 / 76 | 1.556 / 244 | 1.796 / 298 | 474 / 144 |
| [Sage-S2.1-Flash](runs/20261210T005527797405Z/model_05.json) | `Sage-S2.1-Flash` | 1.143 / 97 | 1.357 / 266 | 0.882 / 290 | 475 / 178 |

## 如何判定闭环成功

1. 用独立的对话请求询问 `2 + 3`。五个模型最终都给出 5，表中另列 Qwen 的格式偏差。
2. 在新会话中通过 `tools` 提供唯一的函数 `lookup_parcel`，请模型查询虚构包裹 `PCL-1042`。保留默认工具选择。只有响应中恰有一个原生函数调用、调用 ID 非空、函数名正确，并且 `arguments` 字符串可解析为精确匹配的 JSON 对象 `{"parcel_id":"PCL-1042"}` 时，探针才执行工具。
3. 在本地生成本次随机取件码，将含 `status="ready"` 和取件码的 JSON 通过同一个调用 ID 回传，保留原有工具菜单。最终答复须包含本次取件码，且没有新的工具调用。五次工具请求的 `finish_reason` 均为 `tool_calls`，五次最终答复均为 `stop`。

每个模型顺序发送三次请求，`max_tokens=1024`，超时设置 120 秒，SDK 重试次数为零，未指定 temperature、top_p 或随机种子。模型目录初查及正式运行的目录快照为独立的 GET 请求，未计入 15 次推理。仅使用平台 HTTPS API 和本地 Python 函数，未登录或调度 DGX 作业。本轮验证到 API 与本地工具的边界，未运行此前研究项目的真实模型实验。

## 复用

从项目根目录运行。脚本复用已有锁定依赖。真实调用从环境变量 `PCL_API_KEY` 或被忽略的 `api_test/.env` 中读取同名变量，默认不发请求。每次运行会在 `api_test/runs/` 下新建带 UTC 时间戳的目录。[运行入口](run.py) · [可单独导入的模型探针](probe.py) · [依赖锁](../requirements.lock.txt)

```powershell
# 仅运行离线 HTTP 测试
./.venv/Scripts/python.exe -m pytest -q api_test

# 仅刷新模型目录
./.venv/Scripts/python.exe -m api_test.run --allow-real --catalog-only

# 仅验证指定型号，每个型号最多三次推理
./.venv/Scripts/python.exe -m api_test.run --allow-real --models Qwen4-35B-A3B
```
