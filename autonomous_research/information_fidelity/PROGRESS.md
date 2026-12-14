# 第二阶段归档与离线复算

2026-12-10（上海）。本阶段已结题，裁决为 **NO-GO**。两个独立家族的冻结清单、真实模型请求、所有失败和定向追加条件均已归档。主要验证使用本地 Windows 工作区、既有 MCP-Universe 环境和鹏城 API；公开源码、工作簿、模拟业务状态及模型输出文件均在隔离目录中处理。未申请 GPU。本阶段与先前部署和 Phase I–IV 的实验结果分目录保存。[结论](EXECUTIVE_SUMMARY.md) · [裁决理由](RESEARCH_DECISION.md)

## 从一条命令检查交付

以下命令在 Agent-MCP 根目录执行。第一条离线核对两个冻结文件的散列和抽样排序、36 行逐题数据、54 份 Harbor 原始回执、72 条零售轨迹、20 次新 Agent 试验以及五组发送／终态账本。在本次验收中有 120 条终态记录，0 条待归档。

```powershell
$stage = "autonomous_research/information_fidelity"
& ./.venv/Scripts/python.exe -X utf8 "$stage/verify_stage.py" --final
& ./mcp-universe-lab/.venv/Scripts/python.exe -X utf8 "$stage/baselines/score.py"
& ./mcp-universe-lab/.venv/Scripts/python.exe -X utf8 "$stage/method/witness.py"
& ./mcp-universe-lab/.venv/Scripts/python.exe -X utf8 "$stage/agent_runs/analyze.py"
& ./mcp-routing-inertia/.venv/Scripts/python.exe -X utf8 "$stage/build_dataset_audit.py"
```

| 实验 | 恢复入口 | 原始记录和适用范围 |
|---|---|---|
| 旧证据 | [研究档案索引](prior_inventory.json)、[索引程序](prior_inventory.py) | 读取上一阶段 293 件文件，共 72,250,240 字节。报告、代码、JSON、JSONL 和压缩包索引均有指纹；索引记录机器读取和解析，不代表每行原始 HTTP 内容经人工注释。旧样本只进入校准和已知问题实验。 |
| EXP1 | [冻结与追加协议](EXPERIMENT_PROTOCOL.md)、[逐题表](per_task.csv)、[结果图](audit_figure.png) | [表格复跑](exp1_harbor/REPORT.md)和[零售复跑](exp1_inspect/REPORT.md)各附固定版本、逐步命令、可见角色、环境初始化、原/目标评分器、依赖与数据恢复方式。样本内完整保留 H。 |
| EXP2 | [技术定义](METHOD_EXPLORATION.md)、[世界见证](method/witnesses.json) | 以允许观测下的世界分组和共同可接受交付判断哪些通道足够。支持多个合法答案、替代路径及共享答案的负对照。 |
| EXP3 | [查新](LITERATURE_REVIEW.md)、[基线表](BASELINE_COMPARISON.md)、[逐题预测](baselines/scores.json) | [校准集](baselines/calibration.jsonl)、两个家族的 bundle、[常规请求](baselines/wire)、[官方协议](baselines/published_wire)、[高预算](baselines/sensitivity_wire)、[三题匹配复验](baselines/recovery_wire) 分开保存。静态规则使用本地完整材料，模型审计使用受限视图。 |
| 公开竞品 | [归档和依赖恢复](literature/ARTIFACT_REPRODUCTION.md)、[IBM 官方实验](literature/ibm_control/REPORT.md) | 实际检查 SWE+ 归档；在固定 BenchGuard 源码运行其 instruction 协议，在一个 PyGMT 实例运行官方 DefUse。另有[版本与本地散列](literature/references.json)。 |
| EXP4 | [模型报告](MODEL_EXPERIMENTS.md)、[受控环境与命令](agent_runs/README.md)、[图](agent_runs/outcomes.png) | 官方 FunctionCall Agent、真实 stdio、自定义领域工具、两套上游验收器。每试次保存第一轮及后续请求、完整菜单、执行回执、最终文件、两项验收和结束原因。[实际运行目录](agent_runs/runs) |
| EXP5 | [订单反事实](COUNTERFACTUAL_STUDY.md)、[双世界真值](agent_runs/inputs/order_worlds.json)、[机器结果](agent_runs/results.json) | 10 次试验；中性、同步提示、陈旧提示冲突分开。用公开模拟订单的规则随世界计算验收。[交叉验收矩阵](agent_runs/offline.json) |

## 资源与版本

| 鹏城请求组 | 请求数 | HTTP 200 | 超时 | 输入 token | 输出 token | 输出中推理 token |
|---|---:|---:|---:|---:|---:|---:|
| 真实 Agent，GLM-5.3 与 DeepSeek-V4-Pro | 51 | 48 | 3 | 53,321 | 16,544 | 12,945 |
| 首轮通用及成对，GLM-5.3 | 46 | 45 | 1 | 118,392 | 171,942 | 170,431 |
| BenchGuard 官方协议，GLM-5.3 | 8 | 7 | 1 | 40,721 | 28,672 | 28,672 |
| 两种方法的高预算复验，GLM-5.3 | 6 | 2 | 4 | 3,068 | 12,156 | 11,801 |
| 三题三方法，Sage-S2.1-Flash | 9 | 9 | 0 | 20,808 | 57,103 | 56,826 |
| **合计** | **120** | **111** | **9** | **236,310** | **286,417** | **280,675** |

两类 token 合计 522,727。统计只覆盖返回 usage 的 111 个请求；九次超时在请求总数内，未知用量留空。所有组无自动重试，无模型回退。HTTP 200 内有 34 个 tool_calls、30 个 stop 和 47 个 length，后者均属于审计。最终成功与否另由独立 verifier 判断。真实 Agent 的 41 次原生工具请求与 MCP 实际派发在名称、顺序和参数上全部匹配。平台未给计费金额，未折算人民币。[五组及每一臂的总账](run_summary.json)

主机使用 CPython 3.11.14。Agent 复用 MCP-Universe 1.1.3，源码固定于 `0df6c42717f2a618d34f5b271efd05be462b9e4d`，独立环境中的 MCP 1.13.1、OpenAI 1.106.1、HTTPX 0.28.1、Pydantic 2.11.7 与旧项目锁分离。Inspect AI 0.3.297 的审计环境有独立的 126 项版本锁。Harbor 0.23.0 的真实 Task 加载器在该分支自己的 Python 3.12 环境中运行，评分入口使用匹配发布容器的表格依赖。BenchGuard 和 IBM 的专用 Windows 依赖分别锁定 52 和 3 个发行包。模型名为请求及回包的服务标识，服务端权重快照未单独发布。[部署依赖锁](../../mcp-universe-lab/configs/requirements-win-py311.lock) · [Inspect 锁](exp1_inspect/requirements-lock.txt) · [Harbor 版本](exp1_harbor/HOST_RELEASE_PIN.json) · [审计专用锁与原包](literature/ARTIFACT_REPRODUCTION.md)

表格复跑先前遇到过一个未关闭的工作簿句柄，修正后两个项目级依赖环境复验一致；当时残留的临时文件夹及自动清理被拒的详情已在分支报告末尾记录。根项目实际执行 `./.venv/Scripts/python.exe -m pytest -q`，10 项通过；pytest 对既有缓存目录写入时报一条权限警告。公开归档准备器另有 4 项离线测试通过。重算结果不需要模型凭据；旧的私有配置读取入口仍可与已部署环境共同使用。当前阶段的模型预算已经用完。[表格运行记录](exp1_harbor/REPORT.md) · [归档恢复测试](literature/ARTIFACT_REPRODUCTION.md)

## 在什么证据处停止

自然未知保留原状：18 个旧表格源端无法生成模型消息，54 份表格自然收据缺乏同一产物的双评分，72 条零售历史轨迹没有完整的历史生产提交和全量当时 schema。研究者标签未经独立人工标注；BenchGuard 全套方法、ABA 全套审计、多模型重复取样及真实排名变化未测。两家族 F 的验收测试、已有 C/D 的机器见证和原始模型记录可直接在既有研究或维护工作中复用。恢复入口以上述离线命令为准。
