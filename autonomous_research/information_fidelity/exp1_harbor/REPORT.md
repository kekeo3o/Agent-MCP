# SpreadsheetBench Verified 跨框架审计

从 Harbor 公开发布的 400 道表格任务中冻结抽取 18 道。对预注册的原作者单轮运行器，**18/18 在生成第一条模型消息之前即找不到输入文件**。因此这一组不能用来估计自然信息提前暴露或信息丢失的比例。作为补充，Harbor 文档明确指定的公开 parity fork 是一个实际可执行的源端。在这个端点上，**18/18 用户指令只需重定位文件路径即可与 Harbor 实际加载结果一致，18/18 输入工作簿的二进制内容也一致**。发现的一项可验证变化位于交付文件名的验收规则。现有自然轨迹未显示它造成了样本内 Harbor 失败。[冻结记录](freeze.json) · [逐题审计](audit.json) · [自然轨迹核查](natural_trace_audit.json)

## 样本、端点和证据强度

2026 年 12 月 10 日，在查阅任何入样题内容及成绩前，固定五个上游提交与 400 个完整任务 ID。按 UTF-8 字符串 `IF2-20261210|原始目录ID` 的 SHA-256 升序取前 18，不替补。选家族时已从公开检索摘要知道发布方提到过预览迁移，因此家族选择不是随机，各题未按已知问题或成绩挑选。对固定发布目录的 180 个文件全部核对了 Git blob ID。源仓库的 Verified 压缩包 SHA-256 为 `10ef893dd29cb13ab97143ea787e68cdc9574a13873ab9a54e50b31dc03fc949`。[抽样脚本](freeze.py) · [发布文件索引](port_tree.json)

| 身份 | 实际使用的版本和条件 | 证据层级 |
|---|---|---|
| 冻结源端 | 作者仓库 `49b73a94`，Verified 400 数据，原仓 `inference_single.gen_solution`，默认预览 5 行 | 在临时目录实际调用原函数处理 18 份未改名输入，截获模型调用数为 0。实测错误发生在读工作簿时 |
| Harbor 目标端 | 真实任务仓 `37db1088`，适配器源码 `1e2b71ea`，主仓冻结提交 `c8fa3b94` | 实际复跑适配器，读取发布文件，另以其文档指定的 Harbor 0.23.0 构造全部 18 个 Task，得到实际宿主用户指令。运行其全部 18 份 Python 评分入口 |
| 后增的源端敏感性对照 | Harbor 声明用于 parity 的 `Rebabit/SpreadsheetBench@e5e9b0a7`，执行其中的 `run_agent_on_task` | 从真实 CLI 调用边界捕获用户指令和初始目录。以确定性产物替代模型进程，实测暂存与收集，再执行 fork 比较函数；没有构造提供方私有系统消息 |
| 公开自然运行 | 发布方 PR 160 版本 `0234793d`，Claude Code + Claude Haiku 4.5 的三次 400 题试验 | 打开指定三次试验的公开 fork 收集清单、Harbor 冻结样本 54 个逐题 verifier 回执及 artifact manifest。本文未调用模型复现其得分 |

原仓 Verified 归档含 17 对 `*_init.xlsx` / `*_golden.xlsx` 和 1 对 `initial.xlsx` / `golden.xlsx`（ID 13284）。但官方旧单轮代码只尝试 `1_ID_input.xlsx`；其默认总体评分入口还固定对三个 `*_answer.xlsx` / `*_input.xlsx` 求值，而 Verified 发布的每题只有一个案例。这些是所冻结的入口和发布物不相配。不能据此声称所有作者实验都未运行，或声称原模型实际上收到了预览。对固定 fork 的另一条单轮路径，我们确实从同一文件渲染出了 148–3956 字符的预览。这属于带预览的另一个运行条件。用于 parity 的 fork Agent 路径从一开始就不附预览。[作者单轮代码](https://github.com/RUCKBReasoning/SpreadsheetBench/blob/49b73a94775fb489063f60ca1865e3a650079a79/inference/inference_single.py) · [适配器关于 parity 的说明](https://github.com/harbor-framework/adapters/blob/1e2b71eabe9c9edd811835b9e2a821dbf29e6fb6/src/spreadsheetbench-verified/README.md) · [该实验实际采用的源端](https://github.com/Rebabit/SpreadsheetBench/blob/e5e9b0a757a53bec6a5bb693258e1f909be34898/inference/inference_agent.py)

## 四个维度和正反例

**I，初始信息。** 在可运行的 parity 对照中，两侧均提供实际任务、输入位置、任务类型、待评分范围和输出位置。源端把指令作为 Claude CLI 的最后一个参数，Harbor 将其 Task 加载结果通过 stdin 交给客户端。规范化两处类 Unix 文件路径并去除首尾空白后，18 个完整指令全部相等，18 次宿主 Task 实例输出与发布题文完全相同。源端和宿主没有在这些任务模板显式写入独立系统指令；闭源客户端动态组装的系统消息和线上 API 信封未完整观察。出生日期、人员记录等上下文的五道公开题在可传输 bundle 中标记为仅限本地。所有行都剔除了真实表格值和参考答案值。[CLI 边界和加载器指纹](audit.json) · [无标签基线记录](bundle.jsonl)

**E，附件与状态。** 每道任务的暂存目录只有一个规范化命名的输入工作簿。容器通过 Dockerfile 仅把输入目录拷到工作区。测试和参考文件是独立评分阶段的资产，本文没有向代理提供它们。逐题核对源工作簿与 Harbor 工作簿，以及两个独立评分侧的参考文件，18 对中两组哈希全部一致。五题输入文件含两个工作表，另十三题含一个。因此工作簿行未出现在 prompt 中，并不等价于行内容不再可访问。检查范围限定为任务声明的工件和可达的正常输入路径。[实际初态指纹](audit.json)

**A，执行与工具。** 旧单轮路径的入口是一次生成 Python 文本，随后通过 Jupyter HTTP 接口运行。它和有终端、工作目录及交互工具的 Agent 协议明显不同。用于正式 parity 的 fork 和 Harbor 均采用 Claude Code；前者临时工作目录，后者容器内运行，均有 600 秒任务预算。核验了文件布局、子进程指令参数、写入操作和收集器，有助于解释此次对照。不同机器、CLI 设置及客户端内建工具的逐条线上 schema 未独立捕获，不能称整个动作空间完全相同。此样本中的公布环境并未定义任务专用 MCP 工具菜单。[Harbor 0.23 Agent 接口](https://github.com/harbor-framework/harbor/blob/1e5c5c6db929a10a140d05e606882c671ae20729/src/harbor/agents/installed/claude_code.py)

**V，验收与聚合。** 每题用三种确定性产物交付给两套真实代码。正确内容按要求命名，18/18 对均通过；相同正确字节改放 `output/result.xlsx`，fork 检出其他 xlsx 并复制为规范名，18/18 通过，Harbor 读取指定位置，18/18 失败；按正确名称交付未经修改的初始工作簿，18/18 对均失败。fork 的 `success_alt_name` 只表示收集成功，本文还单独运行内容比较器确认正确。Harbor 的打分程序实际写出了逐题 soft/hard/report；固定 Verified 任务均为单案例，soft 与 hard 在这些试验相同。此为一次共享的文件收集规则在 18 个不同工件上的受控见证。没有运行真实模型来制造错名事件，也未运行 LibreOffice/Excel 重算完整容器；对于公式引擎之间的语义等价性保留判断。[官方评分产物](audit.json) · [复算实现](audit.py)

## 逐题保留

所有行的冻结主对状态均为 H（原单轮无模型消息）。补充的 parity 对照中，B 表示任务与输入经重定位保持，F 表示已执行验证的交付文件名验收差异；这两项可以同时成立。G 适用于发布方已声明改为 Agent 工作流的家族级事实，不能把它算作 18 个独立失真事件。E 方面已知位置与运行环境改变，闭源线上模型信封仍为未知。C/D 仅在已经核对的初始五字段和实际相同的工作簿范围内未见证据。[所有明细](audit.json)

| 冻结次序 | 完整任务 ID | 工作表数 | 主对 / 补充对 | 冻结次序 | 完整任务 ID | 工作表数 | 主对 / 补充对 |
|---:|---|---:|---|---:|---|---:|---|
| 1 | 50324 | 2 | H / B,F | 10 | 57558 | 2 | H / B,F |
| 2 | 59902 | 1 | H / B,F | 11 | 30930 | 1 | H / B,F |
| 3 | 35742 | 1 | H / B,F | 12 | 34033 | 1 | H / B,F |
| 4 | 18935 | 1 | H / B,F | 13 | 91-34 | 1 | H / B,F |
| 5 | 53383 | 2 | H / B,F | 14 | 416-27 | 1 | H / B,F |
| 6 | 353-6 | 1 | H / B,F | 15 | 343-20 | 2 | H / B,F |
| 7 | 37086 | 1 | H / B,F | 16 | 34210 | 1 | H / B,F |
| 8 | 53994 | 1 | H / B,F | 17 | 13284 | 2 | H / B,F |
| 9 | 38969 | 1 | H / B,F | 18 | 399-14 | 1 | H / B,F |

## 自然影响的补查

先冻结公开日志来源、版本、全套三次及已抽中 18 题的纳入规则，再查看具体成绩。fork 发布的 1198 个输出已被收集器统一命名，三次为 399、399、400 个，冻结样本有 53/54 个。三个目录都没有收集前的文件名及 `status/actual_name` 记录。相同的最终名字可以由正常交付或回退产生，因此自然回退率未知。Harbor 端有 54/54 个真实 verifier 的逐题回执，其中 37 次通过，17 次失败均明确报告单元格值不匹配，**0 次报告指定输出文件不存在**。这些 manifest 均未列出可独立检查的输出工作簿。没有证据显示在这个冻结样本中有失败可归因于上述文件名政策。该结果限制把单一验收规则差异提升为独立研究方向。[补查冻结规则](TRACE_PROTOCOL.md) · [聚合与原始证据哈希](natural_trace_audit.json) · [固定公开数据](https://huggingface.co/datasets/harborframework/parity-experiments/tree/0234793d11b6c6d619b4d84ce5fe5e3b02ce9f2a/adapters/spreadsheetbench-verified)

## 复算与局限

从工作区根目录运行下列离线命令。重新下载已缺失的固定公开文件可给 recover.py 加 `--download`。自然回执缓存存在时不必访问网络；冷启动回执审计使用公开下载且不调用任何模型。Harbor 官方包要求 Python 3.12，只有本研究目录内的独立加载器环境使用 3.12；评分审计使用之前部署的 Python 3.11 解释器，并从独立目录导入与发布容器匹配的 openpyxl 3.1.3、pandas 2.2.0、NumPy 1.26.4。另一组 3.1.5、3.1.2 环境复核得到相同 18 个预览哈希及全部验收结果。两次都未调用 GPU 或真实业务服务。[原始数据 SHA 与来源](raw_manifest.json) · [早期独立环境复核](audit_first_environment.json)

```powershell
$s = "autonomous_research/information_fidelity/exp1_harbor"
& ./.venv/Scripts/python.exe -X utf8 "$s/recover.py"
# 只在恢复独立环境时执行
& ./.venv/Scripts/python.exe -X utf8 "$s/setup.py"
& "$s/.harbor/Scripts/python.exe" -X utf8 -B "$s/host_loader.py"
& ./mcp-universe-lab/.venv/Scripts/python.exe -X utf8 -B "$s/bundle.py"
& ./mcp-universe-lab/.venv/Scripts/python.exe -X utf8 -B "$s/audit.py"
& ./.venv/Scripts/python.exe -X utf8 -B "$s/trace_followup.py"
```

适配器重建与实际发布材料不能直接互换。目录中的 180 份文件有 90 份字节相等，规范化换行、首尾空白及 JSON 表示后有 144 份相等。仍有差异的是每题 task.toml（包括资源/网络元数据写法）和评分解析器（新模板额外处理不换行空格）。逐题验收始终使用真实发布版本，本样本 18 个 answer_position 均无此类空格。两套发布方 parity 得分接近可以作为外部背景，不能用来推断是否发生了特定的工具调查。恢复依据以题面边界、实际工作簿及受控产物优先。[源代码重建及实际产物核对](audit.json)

首次离线重放因上游预览函数未关闭 ExcelFile，在 Windows 临时目录清理时中断。后续复跑显式关闭该文件，两环境重复通过。首次尝试留下的 `%TEMP%\spreadsheetbench-replay-pv62lfuz` 含公开夹具和临时评测副本，自动执行环境拒绝了递归清理请求。该残留未用于任何正式结果。
