# τ² Retail 向 Inspect Evals 移植的逐题审计

**18 个冻结任务均未发现任务特定线索提前暴露或必要输入丢失。两套官方评分器对达到轮数上限的处理确有区别。在一组另行冻结的 72 条真实模型轨迹中，这个区别没有改变任何一条的评分。** 逐题审计结构、存档重放和构造见证可分别复算。[逐题审计](audit.json) · [真实轨迹](natural_replay.json) · [默认预算见证](default_boundary.json)

## 抽样与证据范围

从 Sierra Research τ²-bench `377cecff73b873e63430a0acfce00e0eff024855` 对齐至独立维护的 Inspect Evals `463b5bd38e1b2c537a9ba771770912e248cc5882`、评测版本 4-A。选择虚构零售客服对话，因为两方均公开政策、工具、初态数据库、参考动作和验收代码，全部操作可在内存复位。抽题前记录官方 test 40 题，按 SHA256 排序固定 18 个 ID，均保留。官方完整常规评测使用 base 114 题，Inspect 默认也加载这 114 题，覆盖所抽的每个 ID。这是从 test 子集抽取的配对审计，不能用它计算官方全榜成绩。[冻结清单](freeze.json) · [原生版本与分组](https://github.com/sierra-research/tau2-bench/blob/377cecff73b873e63430a0acfce00e0eff024855/README.md) · [Inspect 适配及版本](https://github.com/UKGovernmentBEIS/inspect_evals/blob/463b5bd38e1b2c537a9ba771770912e248cc5882/src/inspect_evals/tau2/eval.yaml)

代码实际调用原生 `get_tasks("test")`、`Orchestrator.initialize/run`、`tau2_retail(shuffle=False)`、Inspect 角色循环、工具包装器和两套官方 scorer。比较时使用普通助手与模拟客户，双方均使用完整公开的 Retail 政策，未开启原生 ground-truth Agent。构造轨迹只替换模型输出来源，使用本地确定性响应，模拟数据库、工具调用、返回和评分均通过各自的真实代码。发行代码和实验代码分目录保存，来源文件逐一校验 Git blob 和 SHA256。[角色边界脚本](bundle.py) · [工具与评分重放](replay.py) · [源文件指纹](sources.json)

## 任务信息和动作

| 通道 | 实际观测 |
|---|---|
| 服务 Agent 的初始输入 | 18/18 个系统指令与政策在折叠空白后相同。原生将固定问候写入助手历史，Inspect 由客户先发一条模型生成的自然语言消息。问候不含题目事实。客户实际首句仍依赖模拟器的生成，无法从题库预知。 |
| 客户模拟器 | 18/18 个系统场景含相同措辞及事实，去空白一致。原生用客服问候来启动客户，Inspect 增加通用的“开始互动，牢记你是客户”启动提示。场景不直接发给客服，后续客户可以通过对话披露。 |
| 材料和初态 | 18/18 个原始、移植任务 JSON 对象逐项相等。所抽各题无附件、历史消息或个别初态补丁。运行时完整数据库哈希 18/18 对相同。隐藏的参考动作/通信目标由 verifier 持有。原生公开的客户、订单和商品为虚构 fixture。 |
| 工具和回包 | 双方服务 Agent 均有 15 个工具，名称、顺序、要求的参数、基础类型/数组元素及去空白后的功能和参数说明一致。Inspect 声明对象拒收未知属性，原生 schema 有 title 等注解。18 条 gold 路径实际产生 78 次对应调用，75 次成功与 3 次错误状态均对应，含错误文本的 OpenAI 兼容投影在一个 JSON 解码层内 78/78 相同。两边全部 18 个参考终态相同。超长非常规参数、其他提供商的序列化和任意非参考路径未穷尽。 |
| 单题验收与聚合 | 此样本的原生 reward basis 均为 DB 与 COMMUNICATE，正常结束时兼顾两项。Inspect 同样检查参考动作产生的数据库与要求沟通的字符串。原生先检查终止码；Inspect Retail 的 solver 到达外循环上限时正常返回，scorer 仍检查数据库与沟通。原生还提供每题多 trial 的 pass^k（一组 k 次都成功），Inspect 声明 accuracy 与 stderr；k>1 的可靠性指标须另外对齐。 |

初始信息一栏判为 **B**，表示任务事实保留、通用开场/角色格式变化。主分类 **F** 来自已重放的验收差异，18 题共用同一实现，独立机制数为 **1**。C、D 均为“在已检查通道未观察到”，没有对所有对话策略、所有可能调用进行完备证明。历史生产代码版本身份单独记 H。题级语义判定由本次研究作出，未获得独立人工盲标。[盲审输入与带角色的辅助通道](bundle.jsonl) · [双方工具定义](schemas.json) · [各题通道](channels.json) · [原生验收](https://github.com/sierra-research/tau2-bench/blob/377cecff73b873e63430a0acfce00e0eff024855/src/tau2/evaluator/evaluator.py) · [Inspect 角色循环](https://github.com/UKGovernmentBEIS/inspect_evals/blob/463b5bd38e1b2c537a9ba771770912e248cc5882/src/inspect_evals/tau2/common/agents.py) · [Inspect 验收](https://github.com/UKGovernmentBEIS/inspect_evals/blob/463b5bd38e1b2c537a9ba771770912e248cc5882/src/inspect_evals/tau2/retail/scorer.py)

## 哪些实际判分不同

| 脚本化证据 | 样本 | 原生通过 | Inspect 通过 |
|---|---:|---:|---:|
| 执行 gold 动作，传达要求的信息，客户正常 STOP | 18 | 18 | 18 |
| 相同 gold 动作与沟通，到达轮数上限时还没有客户 STOP | 18 | 0 | 18 |
| 无工具动作，通用答复，客户正常 STOP | 18 | 1 | 1 |

在前两组，每个脚本从独立数据库开始。第二组使用刚好结束在最后一次客服答复之后的定制上限，原生按单步计，Inspect 按客户和客服的一轮计。另用第一个只含查询动作的冻结题 68，保持指定信息已传达，用**各自官方默认预算**重放。双方客服与客户各发 100 条消息，从固定开场之后逐角色、逐文本比对，全部 200 条完全一致，终态 DB 也一致。原生以 MAX_STEPS 停止并给 0，Inspect 给 1。将这条原生轨迹的终止标记单独改为 USER_STOP，原生得分变为 1。脚本为了隔离评分读取了评测侧所需通信文本；这不代表真实助手能在零次查证下自然取得该事实。[54 组配对重放记录](replay.json) · [默认预算脚本](default_boundary.py)

无动作条件通过的是题 12。其参考退货动作在原生和移植环境均报错，参考查询与转人工不改变计分数据库，且该题没有要求匹配的沟通字符串。两套 scorer 因此都接受空操作+正常终止。这是双方共享的验收特点，不能作为移植异常计数。

## 自然模型轨迹的盲取复核

发现共同的评分边界之后，另行登记真实轨迹筛选规则。固定原仓提交中有 9 条官方 Retail 存档路径，属于 5 个不同 Git blob。按预定 SHA 顺序选择 o4-mini-2025-04-16 客服、gpt-4.1-2025-04-14 客户的 4-trial 公开归档。从其中 456 条取冻结 18 题的全部 72 条，每题 4 条。真实历史轨迹没有筛分，没有挑掉历史失败。[二次协议](NATURAL_PROTOCOL.md) · [选取清单](natural_freeze.json) · [官方公开轨迹](https://github.com/sierra-research/tau2-bench/blob/377cecff73b873e63430a0acfce00e0eff024855/data/tau2/results/final/o4-mini-2025-04-16_retail_default_gpt-4.1-2025-04-14_4trials.json)

72 条均以 user_stop 正常结束。固定原生 evaluator 从存档原始消息重放，72 条均复现公开分数。以同样的历史工具参数实际调用 Inspect 工具，480/480 次返回在解析序列化、错误消息前缀后与记录相符；再将真实客服发言映射到正确的 Inspect 角色，官方 scorer 输出 52 通过、20 失败，逐条与固定原生打分相同。在这个模型、这组题、这四次运行里，**观测的自然翻分为 0/72**。这项复核是对同一历史轨迹换评分器计分，不能重建换宿主后同一模型会怎样生成。[复核程序](natural.py) · [逐轨结果](natural_replay.json)

归档记录的运行时 SHA 为 `c30d59aaa71c65f9b9eb6a8f8636b48945028fcf`。GitHub commit/tree 返回 HTTP 422，固定路径原始文件返回 404。18 个公开归档任务对象、政策、客户模拟说明、角色类型和被访问的工具路径均可对齐，归档未保存当时的完整工具定义和初态数据库哈希。历史生产代码逐字身份为 H。自然轨迹结果支持“本组未观察到停止分歧”；它没有给出分歧在人群或榜单中的发生率。

## 复现

在项目根目录的 PowerShell 运行。首次只下载公开固定源码、数据和依赖，重放阶段禁用外部 socket，不使用模型凭据。3 个构造条件和真实轨迹分别保存每题已核对的状态/返回指纹。源实验与 Inspect 代码均附 MIT 许可证；公开模拟器材料在基准中的实际角色权限独立记录，复现时不要将 verifier-only 或客户专有内容当作服务 Agent 输入。

```powershell
$p = "autonomous_research/information_fidelity/exp1_inspect"
& ./.venv/Scripts/python.exe "$p/freeze.py"
& ./.venv/Scripts/python.exe "$p/fetch.py"
& ./.venv/Scripts/python.exe "$p/freeze_natural.py"
& ./.bootstrap/bin/uv.exe venv --python ./.venv/Scripts/python.exe "$p/.venv"
& ./.bootstrap/bin/uv.exe pip install --python "$p/.venv/Scripts/python.exe" -r "$p/requirements-lock.txt"
& "$p/.venv/Scripts/python.exe" -X utf8 "$p/bundle.py"
& "$p/.venv/Scripts/python.exe" -X utf8 "$p/replay.py"
& "$p/.venv/Scripts/python.exe" -X utf8 "$p/default_boundary.py"
& "$p/.venv/Scripts/python.exe" -X utf8 "$p/natural.py"
& ./.venv/Scripts/python.exe "$p/summarize.py"
```

当前环境为 Windows、CPython 3.11.14、Inspect AI 0.3.297。本次附上 126 项运行依赖的实测锁。首次重放的本地 mock Provider 曾尝试下载分词器估算使用量，被离线约束拦截。最终执行给模拟响应显式指定空计量，不把这些数计入模型用量，真实推理请求为 0。原生和 Inspect 的固定工具与评分逻辑均未改写。三组故意构造的调用路径不能作为观察到的模型行为。[依赖锁](requirements-lock.txt) · [交付文件指纹](fingerprints.json)
