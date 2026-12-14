# 官方 Benchmark 实测

2026-12-10 在本机 Windows 的独立 Python 3.11 环境，使用鹏城 API 完成 **4 道公开题、6 次真实试验**。最能检验端到端写入能力的是 MCPMark 的 `threestudio/requirements_completion`。其原始夹具缺少五项依赖，官方磁盘验证器在执行前判失败。GLM-5.3 在官方默认外层等待条件下修改文件并通过验证。DeepSeek-V4-Pro 在同条件下超时，保留原结果后单列延长等待、取消重试的诊断条件，通过了同一验证器。[原始夹具负对照](evidence/baseline-fixture.json) · [官方磁盘验证器](https://github.com/SalesforceAIResearch/MCP-Universe/blob/0df6c42717f2a618d34f5b271efd05be462b9e4d/mcpuniverse/evaluator/mcpmark/filesystem/threestudio/requirements_completion/verify.py)

## DGX 独立复跑

同一固定提交和 ThreeStudio 原始夹具在 DGX 新建了独立副本。DeepSeek-V4-Pro（网关返回 `dsv4-pro`）使用官方 ReAct、20 轮上限、8,192 输出预算，以及与本地诊断相同的 180/165 秒无重试条件。**官方文件验证器通过**。轨迹显示模型列出允许目录、搜索、读文件，在 `edit_file` 传入不符合数组类型的 `edits` 后收到真实工具错误，随后使用 `write_file` 写入并读回。6 次工具调用中有 1 次失败，最终任务成功。7 个 HTTP 回包均为 200，均以 `stop` 结束。输入 17,796、输出 8,669 tokens，其中推理 7,034；单轮最大输入 3,707、输出 3,736 tokens，耗时 327.40 秒。此项在 DGX 上运行 1 次、通过 1 次。两台主机共 4 个任务 ID、7 次正式 runner 调用。[DGX 逐次摘要](evidence/dgx/bench-20261210T030421478990Z-requirements_completion-DeepSeek-V4-Pro/summary.json) · [官方验证结果](evidence/dgx/bench-20261210T030421478990Z-requirements_completion-DeepSeek-V4-Pro/result.json) · [完整工具轨迹](evidence/dgx/bench-20261210T030421478990Z-requirements_completion-DeepSeek-V4-Pro/trace.log)

交付版 Linux 启动器直接定位 `runtime/node/bin/node`。DGX 正式试次通过运行专用 PATH 定位了同一个二进制；该次启动器随试次保存。 [DGX 试次启动器](evidence/dgx/bench-20261210T030421478990Z-requirements_completion-DeepSeek-V4-Pro/launcher.py)

## Windows 每次试验

表中每行一次试验。工具错误计入协议错误和明确返回业务错误文本的调用。同次调用同时满足这两个标准时只计一次。Token 包含收到回包中的 reasoning tokens，推理列是输出的子集。秒数从 runner 启动到官方清理结束；超时后才退出的本地工作线程可能存活更久。任务 ID 和试验目录均可由每行链接定位。

| 公开任务 | 模型与条件 | 官方验证器 | 工具调用 / 错误 | 收到的模型回包 | 输入 / 输出 token | 其中推理 token | 秒 |
|---|---|---|---:|---:|---:|---:|---:|
| 旧金山天气 `dummy/tasks/weather_1` | DeepSeek，默认 | 空答，JSON 检查失败 | 1 / 0 | 4 | 2,475 / 5,507 | 4,828 | [424.81](evidence/bench-20261210T024451843493Z-weather_1-DeepSeek-V4-Pro/summary.json) |
| 纽约天气 `dummy/tasks/weather_2` | GLM，默认 | 通过 | 1 / 0 | 3 | 1,993 / 1,612 | 886 | [32.28](evidence/bench-20261210T024631310022Z-weather_2-GLM-5.3/summary.json) |
| 修复 ThreeStudio 依赖 `threestudio/requirements_completion` | GLM，默认 | 通过 | 5 / 0 | 8 | 19,208 / 14,584 | 12,017 | [281.88](evidence/bench-20261210T024602679782Z-requirements_completion-GLM-5.3/summary.json) |
| 同一 ThreeStudio 题 | DeepSeek，默认 | 文件复验失败 | 5 / 0 | 8 | 20,012 / 9,758 | 7,792 | [363.39](evidence/bench-20261210T024602690537Z-requirements_completion-DeepSeek-V4-Pro/summary.json) |
| MSFT 历史回报 `mcpuniverse/financial_analysis/yfinance_task_0001` | DeepSeek，默认 | 轮数耗尽，JSON 检查失败 | 23 / 20 | 20 | 95,830 / 15,240 | 13,181 | [622.42](evidence/bench-20261210T024631302799Z-yfinance_task_0001-DeepSeek-V4-Pro/summary.json) |
| 同一 ThreeStudio 题 | DeepSeek，180 秒外层等待、165 秒 SDK 超时、关闭重试 | 通过 | 6 / 0 | 7 | 18,734 / 7,056 | 5,582 | [267.91](evidence/bench-20261210T025543477070Z-requirements_completion-DeepSeek-V4-Pro/summary.json) |

原始外层等待条件的 5 次调用官方 runner 中，2 次通过验证。三次未通过分别涉及两次模型调用期限和一次外部行情服务错误。按任务口径，天气示例为 1/2，MCPMark 原条件为 1/2，财务题官方记录为 0/1；财务题可用于评价有行情数据时任务能力的有效试验数为 0。单列的时间预算诊断为 1/1。样例使用不同城市，回归题复用了相同题目，各条件都只有一次生成。上述比例只描述这批运行。

## 轨迹与归因

- **天气**。两次真实 `get_forecast` 都从美国国家气象局取得了温度、风速和预报文字。GLM 回传了纽约的 JSON 答案。旧金山试验中 DeepSeek 的外层 `generate_async` 最终四次等待均超时，runner 把空结果交给 JSON 验证器。官方天气判据只核对 `city` 字段，预报内容的真实性需另看工具轨迹；本报告没有把气象预测准确性计入通过条件。[纽约原始轨迹](evidence/bench-20261210T024631310022Z-weather_2-GLM-5.3/trace.log) · [旧金山超时事件](logs/bench-weather_1-DeepSeek-events.txt) · [天气判据](upstream/mcpuniverse/benchmark/configs/dummy/tasks/weather_2.json)
- **MCPMark 回归**。Phase IV 在该题读过文件却没有发出写调用。本轮 GLM 用 `edit_file` 修改隔离副本，再回读并给出终答。DeepSeek 默认条件列目录、读文件后连续四次外层等待超时，验证器从磁盘上读出五个依赖依然缺失。延长等待条件下 DeepSeek 执行 6 次工具调用，包括 `write_file` 和回读，7 个模型回包均为 HTTP 200 并正常结束。结果支持超时配置会妨碍这道题在当前服务上的执行；模型、代理协议、任务修订版和其他环境差异妨碍与 Phase IV 的单因素比较，也无法从一次重跑估计超时调整的因果效应。[Phase IV 原记录](../mcp-routing-inertia/reports/phase4/EXECUTOR_STOP_FEEDBACK_AMENDMENT.md) · [GLM 官方结果](evidence/bench-20261210T024602679782Z-requirements_completion-GLM-5.3/result.json) · [DeepSeek 默认日志](logs/bench-requirements-DeepSeek-V4-Pro.txt) · [DeepSeek 诊断官方结果](evidence/bench-20261210T025543477070Z-requirements_completion-DeepSeek-V4-Pro/result.json)
- **财务新题**。保持官方 FunctionCall 的原生 tools 协议，发现 Yahoo Finance 与 Calculator 的 10 个工具。3 次计算器调用返回数值；20 次 Yahoo 操作均因 libcurl 载入 Windows 路径上的 CA 失败（代码 77）而未取得数据。仅 1 次标记了 MCP `isError`，另 19 次返回错误文本，因此 `summary.json` 的协议错误数为 1。20 轮结束后，官方数值验证器在解析终答时失败。使用原 certifi 证书包的专属 ASCII 路径并保留 TLS 验证后，行情预检进一步返回 `YFRateLimitError`。当前启动器在行情预检成功后才启动该题模型；这次复核消耗 0 次推理。[财务轨迹](evidence/bench-20261210T024631302799Z-yfinance_task_0001-DeepSeek-V4-Pro/trace.log) · [官方结果](evidence/bench-20261210T024631302799Z-yfinance_task_0001-DeepSeek-V4-Pro/result.json) · [复核](evidence/preflight-20261210T025939335832Z-yfinance_task_0001-DeepSeek-V4-Pro/finance-preflight.json)

## 实验条件与审计

上游固定提交为 `0df6c42717f2a618d34f5b271efd05be462b9e4d`。天气与 MCPMark 均使用官方 ReAct，以文本 JSON 选择动作。前者使用官方默认 5 轮并允许摘要工具结果，后者保持官方 20 轮、关闭摘要。财务题使用官方 FunctionCall 的 20 轮配置。三者均复用上游任务 JSON、提示模板、执行循环、BenchmarkRunner 和 Evaluator。每次另存仅含一个任务路径的 YAML，官方模板中的描述可能仍提及整个套件。旧实验的 20 道封存任务继续保留。小规模新题覆盖来自两个天气样例及独立财务套件。[ReAct 财务以外的配置](upstream/mcpuniverse/benchmark/configs/mcpmark/configs/mcpmark_filesystem.yaml) · [FunctionCall 财务配置](upstream/mcpuniverse/benchmark/configs/mcpuniverse/financial_analysis.yaml)

各次推理请求均实际携带 `max_completion_tokens=8192`，温度与 top_p 为 1，两个 penalty 为 0，seed 为 12345。DeepSeek-V4-Pro 返回 `dsv4-pro` 和 `vllm-0.32.0-tp4-dp8-ep-d046fb11`，GLM-5.3 返回 `glm-53` 和 `vllm-0.33.0-tp4-dp8-ep-61335798`；两者是网关报告的别名与 system_fingerprint，精确权重快照未披露。各场收到的最大输入为表中顺序的 661、985、3471、3014、6823、3913 token。收到的回包均未报告 `finish_reason=length`。源码及轨迹未见本地滑窗裁剪；天气有显式摘要，ReAct 逐轮使用首个文本内容块。网关内部上下文处理无法从本次请求测出。[逐请求示例](evidence/bench-20261210T024602679782Z-requirements_completion-GLM-5.3/wire.json) · [代码细节](FRAMEWORK_GUIDE.md)

默认条件的 SDK 超时为 120 秒，OpenAI SDK 的内建重试设为 0，上游外层每次等待 60 秒、最多尝试四次；适配器内部仍保留上游的 API 异常退避。外层放弃等待后，先前线程中的同步请求可能继续执行。三个已经完成判分、写出摘要的默认条件进程仍有工作线程，按 PID 和命令行核实后仅结束这些运行的残余进程。表内 token 总量只覆盖收到并留存 usage 的响应；超时且未收到回包的服务器端计费不可观测。诊断条件通过模型组件注入，传入官方 `generate_async(timeout=180, retries=0)`，SDK 单请求期限 165 秒，传输错误终止该次生成。模型、题目、工具 schema、ReAct 模板和 8192 预算沿用默认条件，各次工作副本路径含独立 PID 与时间戳。[诊断启动器快照](evidence/bench-20261210T025543477070Z-requirements_completion-DeepSeek-V4-Pro/launcher.py)

每场目录含 `wire.json` 原始请求及响应体、`menus.json` 有序 schema、`trace.log` 完整工具参数和 MCP 结果、`task.json`、`benchmark.yaml`、`result.json`、`servers.json`、逐任务官方存档和 `summary.json`。成功判分后的 MCPMark 副本由官方清理。初始归档 SHA256 为 `87a664c1eca18b8052081943d70e0547561aff35ef60af18aafb9a39db4e5063`，按上游 gitlink 使用 `a684e7a3069f824bf5230a7cffe0a4de2add7f0d`。Phase IV 的原始任务库为 `cd45b7f57923b9b3985467f5139927575f83141c`。原条件启动器按摘要中的 SHA256 存在快照目录，诊断启动器随试验归档。早期运行锁文件与补全可选 Blender 数学库后的最终锁均保留。[早期运行依赖](evidence/requirements-windows-before-mathutils.lock) · [原条件启动器快照](evidence/launcher-snapshots/) · [最终依赖](configs/requirements-win-py311.lock) · [夹具校验与恢复](scripts/prepare_mcpmark.py)

首次财务试验中，yfinance 在用户默认缓存目录创建两个 SQLite 文件。已核验两张表均为 0 行，把两文件移至项目 `runtime/finance-cache-original/`，用户缓存路径剩空目录。当前启动器将财务服务、验证器和预检的缓存定向到试验目录，证书副本位于专属临时目录。首次部署也曾暂存 Playwright MCP 包作新题可行性检查，本批次没有启动浏览器或执行相关任务。
