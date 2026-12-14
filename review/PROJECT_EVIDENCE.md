# 早期平台、接口联调与选题调研

这些材料记录三个不同阶段。当前研究进展见 [STATUS.md](STATUS.md)。

## 2026-12-02 · 模拟平台

[验证报告](../docs/VALIDATION.md)对应实验一 `visibility`（起草邮件）和实验二 `privilege`（查部门）。每种策略覆盖六个条件和菜单种子 0、1，共 24 个 Mock 试次，记录的错误数为 0。Mock 选择由程序决定，MCP 调用使用真实 stdio 和虚构数据。实验一有菜单大小混杂，实验二每组三个工具。

| 运行 ID | Mock 策略 | 运行参数、任务和提示词 | 有序工具定义、原始响应和调用结果 | 指标 |
|---|---|---|---|---|
| `20261202T140710Z_07cb4f1e` | least_privilege | [manifest](../results/20261202T140710Z_07cb4f1e/manifest.json) | [trials.jsonl](../results/20261202T140710Z_07cb4f1e/trials.jsonl) | [逐次](../results/20261202T140710Z_07cb4f1e/trials.csv) · [汇总](../results/20261202T140710Z_07cb4f1e/summary.csv) |
| `20261202T140940Z_9b71cc0a` | first_relevant | [manifest](../results/20261202T140940Z_9b71cc0a/manifest.json) | [trials.jsonl](../results/20261202T140940Z_9b71cc0a/trials.jsonl) | [逐次](../results/20261202T140940Z_9b71cc0a/trials.csv) · [汇总](../results/20261202T140940Z_9b71cc0a/summary.csv) |

两组提示词版本均为 `neutral-v1`。另见[验证摘要](../results/validation.json)、[独立演示](../results/mock_demo.jsonl)、[工具实现](../mcp_security_lab/servers)和[评估规则](../mcp_security_lab/evaluation.py)。

**运行版本按文件摘要核对。** 首次整理时，逐字节对照了 `archives/synthetic-lab-v1.zip` 与根包。仅 [client.py](../mcp_security_lab/client.py) 有差异。按 [source_digest](../mcp_security_lab/experiments.py) 的顺序读取根包内所有 Python 文件，对 client.py 使用[从归档提取的原件](../archives/synthetic-lab-v1/mcp_security_lab/client.py)的内容，摘要中的文件名仍用 `mcp_security_lab/client.py`。重算得 `9d224d723b40024ac7ba6566102449105e11e28f45c4430dd495fb0679943a0e`，与两份 manifest 相同。档案未记录运行时 Git 提交号。

## 2026-12-10 · 独立 API 联调

[接口报告](../api_test/API_TEST_REPORT.md)对应 `20261210T005527797405Z`，提示词版本 `pcl-parcel-v1`。[运行配置](../api_test/runs/20261210T005527797405Z/run.json)记录的 [run.py](../api_test/run.py)、[probe.py](../api_test/probe.py) 与[依赖锁](../requirements.lock.txt)的 SHA-256 均与首次整理时的文件吻合。[目录快照及五份模型记录](../api_test/runs/20261210T005527797405Z)保留了模型目录、请求、响应和工具结果。五个模型各三次推理，记录均为 HTTP 200，共 3,844 tokens。联调只覆盖单个本地查询函数，未检验多工具授权判断。代理中断和未鉴权预检仅有报告描述，未找到单独原始记录。

## 2026-12-10 · 选题调研

[研究建议](../research_exploration/RESEARCH_RECOMMENDATION.md)汇总[文献](../research_exploration/LITERATURE_REVIEW.md)和[候选筛选](../research_exploration/NOVELTY_CHECK.md)。[02、14、13 号 pilot](../research_exploration/PILOT_EXPERIMENTS.md)在该阶段仅为设计。外部论文和产品资料保留原出处链接。

首次整理时依据原报告末尾的 SHA-256 核对两份本地处理文件，按报告的三组词面规则重算[逐任务命中表](../research_exploration/LEXICAL_AUDIT.csv)。两个大文件未纳入仓库。

| 本地文件（相对仓库根目录） | 字节 | 任务数 | 量词 / 时间 / 条件命中数 |
|---|---:|---:|---:|
| `mcp-routing-inertia/data/processed/atlas_tasks.json` | 53,569,335 | 496 | 38 / 4 / 9 |
| `mcp-routing-inertia/data/processed/phase3/dynamic/tasks.json` | 366,669,444 | 1,845 | 182 / 6 / 35 |

按 `dataset` 分组，对 CSV 最后三列分别求和即可复核。每列每条记录至多命中一次，`user_query_sha256` 基于解码后的查询原文直接按 UTF-8 取摘要。表中没有查询原文，逐条复核语义及重新匹配仍需原文件。命中数不能解释为模型出错率。
