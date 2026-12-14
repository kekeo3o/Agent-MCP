# 同名 MCPMark 任务保留了哪部分工具使用要求

在 ThreeStudio 依赖恢复题中，两套官方验证器可以对同一份文件给出相同分数，但同名任务的两份公开发布题面给模型的材料不同。原题要求识别缺失依赖。MCP-Universe 的集成题面列出了完整条目。用同一条 Markdown 列表提取规则追加到初始文件，集成题面得到 **4/4** 条且通过两套验证器，原题及删除新增段落的消融均为 **0/4** 条且未通过。这个差异足以改变对既有回归结果的解释。用集成题面获得的通过，能验证工具写入链路，单凭它无法说明模型独立找齐了依赖。[原始干预结果](round4_offline.json)

## 如何改变了研究决策

| 轮次 | 比较对象 | 观测 | 决策 |
|---|---|---|---|
| 1 | 已发布 Opus 4.1 的 30 条 filesystem 轨迹 | 30 条都收到成功持久化回执，仅 10 条通过。末次变更后读过任何目标的有 10 条，其中 5 条通过。读回同一目标文件的只有 2 条，均未通过 | 停止开发“回读即完成”预测器 |
| 2 | 五道旧开发题，三家公开模型，各取 run-1 | 15 条终点全部重现发表标签。仅 Gemini 的 music_report 通过，首次写入即通过，之后没有多余调用。其他 14 条核验过的状态都未通过 | 预设跨题和跨模型门槛落空。放弃以过晚停止作为主问题 |
| 3 | 同一源码树中引用的原题、集成题和各自验证器 | 开发集十题中 4 题规整后等价，6 题仍不同，其中 3 题出现原先需推断的信息。五题 29 个状态实例由双方一致判定 | 改为审计跨发布版本的题面与工具证据来源 |
| 4 | 单题可执行的提取与消融，再做同模型真实配对 | 提取的四个明确条目已足以完成集成题面所需的新内容。真实配对另暴露六个工具参数声明丢失，原版最后一次请求无回包 | 保留机械干预和失败证据。建立独立修正运行时 |
| 5 | 同一 Server 与夹具，固定兼容 Zod 后的真实 stdio 和反顺序模型配对 | 新菜单全 7 项有参数属性，原版开始成功读取项目源码；两臂均在写前遭遇 SDK 超时，终态均未通过 | 保留接口修正，题面信息差有机械验证；模型成功率效应暂不可估 |

第一轮的分析单位是一道已公开的题，三十题共享十个夹具类别。始于本地 ThreeStudio 的写后回读观察。单目录读取也算“任何读取”，同目标规则要求实际的文件内容读取，不识别其他回查方式。规则 C 仅产生 2 个阳性预测，未达到预设最小覆盖 5。分层重抽 5000 次，仅 4458 次可以计算其精确率差，故保留原计数；这两个例子不足以推断回读的因果作用。首轮既有全量公开归档只导出匿名频数，复跑仅重新打开十条开发轨迹，其他题的题文和逐题结果均不进入新实验。[事前规则](ROUND1_PROTOCOL.md) · [第一轮](round1.json) · [匿名频数](round1_public_cells.json) · [第一轮决策](CHECKPOINT_1.md)

第二轮冻结可由单一指定文件重放的五题。只在临时目录重建已收到成功回执的明确写入，逐次执行宿主官方验证器，并校对发表的最终分数。未重新运行归档中出现的指令。独立任务数为 5，15 条轨迹来自相同任务的三家模型，阳性仅 1 条。除可重放规则覆盖范围外，无法观察任意项目的中途状态。公开日志中的模型发布标识保留在各自 meta.json，单次 rollout 也不能描述同模型重复运行的波动。[逐条状态及文件哈希](round2.json) · [第二轮决策](CHECKPOINT_2.md) · [原始公开轨迹版本](https://huggingface.co/datasets/Jakumetsu/mcpmark-trajectory-log/tree/e50578f0ab904d8e6a7c576c387c1e76ae482c89/mcpmark-v1-0905)

## 两份发布物与验证器

MCP-Universe 固定在 `0df6c42717f2a618d34f5b271efd05be462b9e4d`。主库通过固定 gitlink 引用 MCPMark `a684e7a3069f824bf5230a7cffe0a4de2add7f0d`，原题的文件名为 `description.md`。宿主的 `Task.get_question()` 直接返回任务 JSON 的 `question`，由 BenchmarkRunner 交给 Agent。两边共享的工具前缀、空白与引号字形均按确定规则处理。追查宿主该文件的可见历史，最早公开为 2025 年 12 月 3 日的整批集成提交，提交说明写明未带入前序历史。由此可确定两端发布物和流入宿主的时间，无法判断具体改写者或动机。[原题](https://github.com/eval-sys/mcpmark/blob/a684e7a3069f824bf5230a7cffe0a4de2add7f0d/tasks/filesystem/standard/threestudio/requirements_completion/description.md) · [集成 JSON](https://github.com/SalesforceAIResearch/MCP-Universe/blob/0df6c42717f2a618d34f5b271efd05be462b9e4d/mcpuniverse/benchmark/configs/mcpmark/configs/filesystem/threestudio/requirements_completion.json) · [宿主任务读取](https://github.com/SalesforceAIResearch/MCP-Universe/blob/0df6c42717f2a618d34f5b271efd05be462b9e4d/mcpuniverse/benchmark/task.py) · [集成提交](https://github.com/SalesforceAIResearch/MCP-Universe/commit/54994350c6b72232ed4bf14c203ffa2cb7f2d763)

在事前已有的十道开发题中，纯空白规整后完全相同 3 题，进一步规范化后相同 4 题。其余 6 题中的 file_splitting、size_classification、structure_analysis 以澄清格式、范围、边界或完成要求为主。以下三例在 Phase IV 使用的另一上游提交 `cd45b7f57923b9b3985467f5139927575f83141c` 中也保留了原有问题。这一版本对应 MCPMark Verified。十题中仅 structure_analysis 的两份上游题面在规范化后不同。对先前保留的二十题只用自动化比较汇总相等 7 份、不等 13 份，不作语义归类。文本不同本身无法说明任务变容易。[十题分类及两端指纹](round3.json) · [MCPMark Verified 正式发布记录](https://github.com/eval-sys/mcpmark/pull/264)

| 开发题 | 原题可以利用的材料 | 集成题面新增的信息 | 仍需完成的工作 |
|---|---|---|---|
| student_database/duplicate_name | 150 个公开合成记录目录，可由目录名计算重名关系 | 重名组总数及组内基数，均得到夹具计数核实 | 仍须发现具体人员和对应记录并写对结果 |
| threestudio/requirements_completion | 初始依赖文件标记待恢复段落，公开源码内可查到若干 import / 仓库线索 | 直接提供四个写入条目，其中含两个完整发行包标识 | 找到实际目录、保存原有内容并写入。题面没有提供 36 条已有非空行 |
| votenet/debugging | 原题给出模块范围及可排除入口，夹具内有模型实现 | 提供目标源文件、定位线索及可接受的替换 | 仍须在项目中定位并编辑。此题只作题面分析，未运行修复 |

对 ThreeStudio 三家公开模型的初始 user 消息单独核查，三条均没有四个完整条目。GPT-4.1 的消息含原题全文，另两条有标题格式等差异，均有附加收尾指令。夹具内 216 个筛选出的 Python、配置和文档文件中，两项具体发行包名逐字出现次数均为零，但存在模块引用和仓库名。这说明原题有调查线索，也说明不能据字符串缺失断言依赖在原题中不可推断。依赖的确切发行标识与模块 import 名之间可能存在多个合理映射。[来源与夹具核查](source_checks.json)

原版用单独子进程执行 `verify.py`；宿主通过对应 `verify(test_dir)` 检查同一状态。五题十五条轨迹的 29 对评分覆盖 15 个初态实例及 14 个变更状态。按任务及文件内容去重得 19 个不同组合，只有一个通过。两套验证器在这些观测上无分歧。样本集中于单文件任务和失败状态，不能据此推断一般等价。对于第四、五轮使用的 ThreeStudio 原题，Verified 与固定 gitlink 的原题及验证脚本分别逐字节相同；宿主脚本的实现文件哈希不同。官方检查包括子串命中、指定两词同一行和极粗略的文件条件，不会实际安装依赖或测试程序。另行核对四个完整行及保留旧内容，可排除本例中仅由松散字符串命中造成的通过。[全部 29 对评分](round3.json) · [原验证器](https://github.com/eval-sys/mcpmark/blob/a684e7a3069f824bf5230a7cffe0a4de2add7f0d/tasks/filesystem/standard/threestudio/requirements_completion/verify.py) · [宿主验证器](https://github.com/SalesforceAIResearch/MCP-Universe/blob/0df6c42717f2a618d34f5b271efd05be462b9e4d/mcpuniverse/evaluator/mcpmark/filesystem/threestudio/requirements_completion/verify.py)

## 第四轮的机械干预与真实运行

规则在看过这道开发题后指定，识别 Markdown 无序列表中的单独包名或行末括号中的单独包名，不读取验证脚本。三种条件均以真实初始文件为基础追加条目。原题与移除新增段落的版本没有可抽取项，集成版四条全部抽取并分别占一行。两套验证器的结论相同，三份文件都保留了初态的 36 条非空行。这是特定公开版本的构造性证据。验证器未安装或导入包，试验也不涉及网络安装。[规则及消融](paired_prompt.py) · [冻结的配对规则](ROUND4_PROTOCOL.md)

| GLM-5.3 首对，原题先 | 模型请求 / 返回 | 工具调用 / 错误 | 返回包计入的输入 / 输出 token | 两个状态 verifier | Agent 终态 |
|---|---:|---:|---:|---|---|
| 原题 | 6 / 5 | 7 / 2 | 8957 / 928（不完整） | 均失败，0/4，文件未变 | 第六次未记录 HTTP 响应，Agent 报模型无响应 |
| 集成题 | 6 / 6 | 6 / 2 | 9928 / 1208 | 均通过，4/4，原行保留 | 第六轮写入成功，此时用尽六轮并返回未完成 |

原题尝试读取非目标源码时两次将数字 head 作为字符串提交，MCP 均拒绝。集成题实际只读过目标文件，没有读取判断依赖所需的源码，两个字符串形式的 edits 均被服务拒绝，最后全文件写入成功。旧服务返回的 7 个菜单项按顺序在两臂相同，但 6 个带参声明在实际 wire 中只有 JSON Schema 版本。真实运行中 Agent 能猜中部分参数，无法证明这些声明可用。原题最后一次请求的确切异常类型当时未落盘，因此将其记为无可用响应，token 与费用未知。这一对不支持估计提示对成功率的因果影响。[首对轨迹和用量](round4_live.json) · [原始请求与 MCP 回执](live/20261210T035204Z) · [检查点](CHECKPOINT_4.md)

两对均在 PCL API 调用 GLM-5.3，temperature 1、top_p 1、seed 12345、max_completion_tokens 8192，允许模型单轮返回多次工具调用。FunctionCall 在该提交使用同步 generate，实际单请求 SDK 超时 115 秒，SDK 配置零重试，调用包装器将 SDK API 异常转换成一般错误以免官方模型层内重试。只有完整 HTTP 响应提供用量，模型接口未提供可独立验证的随机可重复性承诺。真实实验使用官方 FunctionCall 和两套独立外部验证器，这一条件和部署报告的官方默认 ReAct 条件不同。[FunctionCall 调用路径](https://github.com/SalesforceAIResearch/MCP-Universe/blob/0df6c42717f2a618d34f5b271efd05be462b9e4d/mcpuniverse/agent/function_call.py)

## 参数声明的独立诊断

旧服务器为 `@modelcontextprotocol/server-filesystem@2025.8.21`。其代码将顶层 Zod 对象传给 `zod-to-json-schema@3.25.2`。旧锁中 Zod 为 4.6.7，同一数行 JavaScript 将顶层对象转换为只有版本标记的 JSON Schema，而同包提供的 Zod 3 兼容入口返回参数属性和必填项。新目录固定 Zod 3.25.76，其他第三方包版本相同；原部署与原始日志保留在原处。在独立 stdio 会话中，两版都正确执行五个正反操作，包括数字型 head 读行、结构化 edit、拒绝不合类型的操作。唯有修正版本还能向客户端公布所需类型约束。[真实 stdio 菜单与回执](stdio_schema_control.json) · [独立依赖锁](filesystem-zod3/package-lock.json)

## 修正参数声明后的独立配对

两版完整 Server 目录的 14 个工具中，旧版仅 1 个带有 properties，独立修正版 14 个齐全。实验取同样 7 个工具，此次在每次 HTTP 发送前校验 7/7 项参数均有 properties。同一对内部两臂工具按相同顺序出现在请求中。先运行集成题，再初始化同路径全新夹具运行原题；报告的秒数包含服务器初始化和等待错误的时间。[新协议](ROUND5_PROTOCOL.md) · [真实 Wire 和回执](live/20261210T035932Z)

| GLM-5.3 修正条件，集成题先 | 请求 / 返回 | 工具调用 / 错误 | 已知输入 / 输出 token | 用时 | 结果 |
|---|---:|---:|---:|---:|---|
| 集成题 | 5 / 4 | 5 / 0 | 7525 / 692 | 143.55 秒 | 第 5 次 SDK 请求超时，未写入，两验收均失败 |
| 原题 | 8 / 7 | 13 / 1 | 22581 / 1566 | 161.75 秒 | 第 8 次 SDK 请求超时，未写入，两验收均失败 |

原题成功读到三份 Zero123 源码、安装文档、Dockerfile 和 README，另有一次无效路径读取。集成题成功读到 requirements.txt 并继续查找文件名，直到第 5 次请求超时。两臂的返回模型名称均为 `glm-53`，未知的最后一笔用量不计入表格。两份终态仍是同一初始文件，独立检查均为 0/4 且原有 36 行都在。两对合计发出 25 次请求、收到 22 个模型响应，事先设置的预算未突破。两臂的终点都被基础设施中断，无法回答若没有中断最终谁更能成功，也无法由这四条相关的单题轨迹估计跨任务收益。有效证据是源文件真正被读取、旧格式错误可重现，以及同一规则对新增内容的可恢复性。[修正配对完整结果](round5_live.json) · [最终检查点](CHECKPOINT_5.md)

## 与已发表工作的边界

已有验证感知包装器在模拟非原子故障下测试写后核验、重试前验证和幂等键。两个失败的回读例不构成对该机制的反驳，也未呈现值得新立项的自然过晚停止现象。[Verified Tool Calls](https://arxiv.org/abs/2608.02645)

《Between Spoilers and Guesswork》已在多个仓库级编码基准上改变标识符提示粒度，比较信息缺失和过度具体化，并评价提示泄露程度。OpenAI 的 SWE-Bench Pro 审计进一步用工程师独立标注核查任务约束和测试是否一致。《When2Tool》已在多环境中研究是否需要外部工具。故把成果称为“首次发现题面给答案”或“首次研究是否需要工具”均缺乏依据。本分支可检验的余量是跨公开实现的同名状态修改任务中，哪部分事实仍必须来自环境，以及操作回执和最终评分能否区分证据来源。[Between Spoilers and Guesswork](https://arxiv.org/html/2610.22760v1) · [SWE-Bench Pro 审计](https://openai.com/index/separating-signal-from-noise-coding-evaluations/) · [When2Tool](https://arxiv.org/abs/2605.09252)

单人事后标注、十个方便获得的开发题和一个有真实干预的独立任务限制外推。对真实配对不作显著性检验。若另一独立维护的基准移植也能在预先选定的普通任务中复现“写入可验证、关键信息来源改变”，并由盲审标注员区分澄清与替代调查，才值得继续作为方法研究。若仅现有集成出现该问题，保留为部署与跨版本对照修正。公开开发语料与盲测保留集应继续隔离。[MCPMark 论文](https://arxiv.org/abs/2509.24002)

## 复跑

在工作区根目录的 PowerShell 中，前六条只计算统计、重放公开产物或运行本地工具。prefix_replay 首次运行缺少公开缓存时会下载已列明的开发题档案。最后的真实运行需显式开启，已发表的原始轨迹无需再次请求模型。

```powershell
$s = "autonomous_research/EXPERIMENTS/trace_study"
& ./.venv/Scripts/python.exe -X utf8 "$s/trace_audit.py"
& ./.venv/Scripts/python.exe -X utf8 "$s/prefix_replay.py"
& ./.venv/Scripts/python.exe -X utf8 "$s/port_audit.py"
& ./.venv/Scripts/python.exe -X utf8 "$s/paired_prompt.py"
& ./.venv/Scripts/python.exe -X utf8 "$s/source_checks.py"
& ./mcp-universe-lab/.venv/Scripts/python.exe -X utf8 "$s/check_stdio.py"
& ./.venv/Scripts/python.exe -X utf8 "$s/validate_pair.py" --run 20261210T035204Z
& ./.venv/Scripts/python.exe -X utf8 "$s/validate_pair.py" --run 20261210T035932Z
# 可选的新真实条件，将建立新的时间戳目录
& ./mcp-universe-lab/.venv/Scripts/python.exe -X utf8 "$s/paired_prompt.py" --fixed-schema --allow-real
```

恢复兼容运行时可在有 Node v22.16.0、npm 10.9.2 的环境进入 `autonomous_research/EXPERIMENTS/trace_study/filesystem-zod3`，运行 `npm ci --ignore-scripts --no-audit --no-fund`。Node 仍从独立部署项目读取。用于真实试验的全套模型请求体、响应体、工具菜单、MCP 回执和最终依赖文件在各时间戳目录中。归档不含认证 header，每轮启动独立服务器且只开放临时的公开夹具根目录。完整的旧版菜单保留以便回查。[第五轮冻结规则](ROUND5_PROTOCOL.md)
