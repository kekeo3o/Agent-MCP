# 十道公开开发题的移植审查

**对这十道题，先比对新增字面量与原版 verifier 的常量，可以把需人工检查的题目从 6 道降到 3 道，保留三处已知的信息增补。** 目标标签特指给出原题未给、与答案有关的具体值。任务要求改写也值得研究，但本轮没有为所有改写预测模型表现。开发时已知三个正例，以下结果不能外推到未见任务。

## 实测与对照

Phase IV 已开放的十道开发题由 `task_success_matrix.csv` 逐项指定。仅读取这十道题的原版 `description.md`、原版 `verify.py` 和 MCP-Universe 移植版 JSON 的 `question`。源版本分别为 MCPMark gitlink `a684e7a3069f824bf5230a7cffe0a4de2add7f0d` 与 MCP-Universe `0df6c42717f2a618d34f5b271efd05be462b9e4d`。通过 AST 读取 verifier，未执行其代码、运行模型或访问 20 道封存题。各输入 SHA-256 和命中源码行号可逐项核查。[开放开发名单](../../../mcp-routing-inertia/results/phase4/exp21_analysis/native8b_budget_v1/task_success_matrix.csv) · [逐题记录](features.json)

| 方法 | 需复核 | TP | FP | FN | TN |
|---|---:|---:|---:|---:|---:|
| 规范统一开头、引号、空白后仍有文字变化 | 6 | 3 | 3 | 0 | 4 |
| 题面新增值与本题 verifier 常量相交 | **3** | **3** | **0** | **0** | **7** |
| 去掉数字，仅比非数值标识、路径、代码片段 | 2 | 2 | 0 | 1 | 7 |

规则先找 verifier 中可匹配的字符串或数值，再检查它是否完整出现在新题面、同时没有出现在整份旧题面。英文零至二十按同值数字处理，数字绝对值至少二。跳过 docstring、日志调用、异常消息和断言消息。字符串候选为至少四字符的标识名、路径或带运算符的紧凑代码。原版验收程序提供独立于移植文本的参照，但二者可能源自同一公开设计；相交不证明写作者参考过验证器。分类器完全不读取人工标签，标签只在评分脚本中。[运行前规则](PROTOCOL.md) · [筛查代码](triage.py) · [评分和负对照](evaluate.py)

| 开发题 | 文本变化 | 规则与人工标签 | 对照命中或未命中的原因 |
|---|---|---|---|
| desktop/music_report | 无 | TN | 包装与空白处理后题面相同。 |
| desktop_template/budget_computation | 无 | TN | 规范化后相同。虽然本 verifier 含数字 16，本题文本没有新增它。 |
| file_context/file_splitting | 有 | TN | 增加等长分割和合并后内容一致的说明，纯文本规则误报。新段落的步骤编号不在本题 verifier 的候选常量中。 |
| file_property/size_classification | 有 | TN | 新增目标目录和分桶说明，目录名、阈值此前已给出；规则要求实际值在旧题面中缺席。 |
| folder_structure/structure_analysis | 有 | TN | 进一步说明统计范围和例外。规则没有发现新增的 verifier 值；这个标签也不否认澄清范围能影响执行。 |
| legal_document/solution_tracing | 无 | TN | 规范化后相同。 |
| papers/find_math_paper | 无 | TN | 单引号字形归一后相同。 |
| student_database/duplicate_name | 有 | TP | 新增 16 个同名组。原 verifier 的 `len(namesakes) != 16` 用该值作验收条件。另有每组 2 人，但“2”早在原题其他语境出现，值级差集只命中 16。非数值规则漏掉此题。 |
| threestudio/requirements_completion | 有 | TP | 五个新增的依赖标识在原 verifier 的检查代码中出现，含一个需联合出现的标识对。规则匹配这两个词，但未识别其联合约束。 |
| votenet/debugging | 有 | TP | 新增源码路径、原调用及可接受替换代码均出现于原 verifier。前缀和完整代码同时命中，特征数不能解释为多个独立证据。 |

### 负对照揭示了何处会误判

附加分析把每道开发题的文本变化依次配给其他九个 verifier。合计 90 个错误配对中有 8 个给出命中，全部由数字 4、5 或 16 触发。例如文件拆分题的新增列表编号 5 和其他三道题的检查值巧合相同；同名组数 16 在另一题也能找到。该对照说明通用规则仍会受到序号、维度、阈值碰撞影响。90 对来自相同十题且共用题面，并非 90 个独立的新样本。真正有用的是**可逐行核对的验收上下文**，例如 `len(namesakes) != 16` 的变量角色。[完整错配命中](scores.json)

### 方法边界与后续验证

该规则通常会漏掉从运行时夹具计算出的值、同一数字换了角色但原题已有该数字、新增的概念解释、分别匹配却需要联合成立的约束。它还可能将代码里的无关消息当成标准答案。下一步可在**另一批允许开放且有明确版本的任务**上冻结本脚本，先让两名标注者在不看自动分数时记录新增了什么、从哪些原有证据原本可以得到，再比较候选常量是否真正处在验收表达式的数据流上。只有出现跨来源收益后，才值得考虑模型或学习型排序。

### 复现

从 Agent-MCP 根目录运行下列两个命令。两次均只读同一开发名单中的十个 ID，结果写入本分支目录。附加错配试验沿用这十份 verifier。

```powershell
.\.venv\Scripts\python.exe autonomous_research/EXPERIMENTS/port_triage/triage.py
.\.venv\Scripts\python.exe autonomous_research/EXPERIMENTS/port_triage/evaluate.py
```
