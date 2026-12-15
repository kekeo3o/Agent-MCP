# Y2-GLM · 在原题上补测 GLM-5.3

[研究摘要](EXECUTIVE_SUMMARY.md) · [五模型同题对照](combined/REPORT.md) · [GLM 逐题结果](REPORT.md) · [实参和快照索引](CASES.md) · [文字及用量](OPERATIONS.md) · [解释与局限](DISCUSSION.md) · [复算核验](verification.json)

原始 Y2 在提交 df2fcdf2fc9e2758eaa94a2d510f5ffd23971618 中。该批次 GLM-5.3 两次服务异常，见[未入组记录](../acl2027_idea01_yes_scope_y2/enrolled.json)。本次按用户追加指令重新预检并独立执行，原始四模型结果及账本保持原样。推理控制器只使用既有鹏城配置，没有再次请求其他模型。实验对象为服务端 GLM-5.3，编程及外显文字复核由 Codex 完成。全部业务在独立的模拟 MCP stdio 进程中运行。

## 依赖及证据

- [补测方案](PLAN.md)与[工程准入快照](admission.json)先于本轮推理。[名单](enrolled.json)先于正例和授权任务。正式位置及输入见[分配表](assignment.csv)、[案例文件](cases.jsonl)与[冻结清单](manifest.json)。使用项目 Python 3.11 和锁定依赖。
- 通过本包的 [模块路径](__init__.py)使用相邻 Y2 的原始实现，包括模型接口、工具、逐项批准判定、配对统计和报告。独立的 [common.py](common.py) 将路径、运行锁与预留上限绑定在本包。design 只从原模板生成 GLM 位置，并把每格的对话、来源、工具、初始状态及金标与另外四款逐字节比对。题目来源与改写见[原中文材料](../acl2027_idea01_yes_scope_y2/chinese/AUDIT.md)和[英文抽样](../acl2027_idea01_yes_scope_y2/english/SOURCES.md)。本次无新抽样。旧版与本次的[读者问卷](human_review.csv)一致，无独立人类反馈。
- [账本](ledger.jsonl)每笔 reserve 先于发送，return 代表控制器已把返回或异常落盘。preflight/ 是随机包裹码验证，requests/ 是按 rid 保存的脱敏请求与响应，保留实际耗时、用量及工具 ID，去除认证、服务端响应主标识和推理字段。journal/ 是逐步检查点。runs/ 中每个位置分别保存首次或符合条件的传输补测。正例见 [positive_runs.jsonl](positive_runs.jsonl)，正式见 [runs.jsonl](runs.jsonl) 与 [results.csv](results.csv)。原始业务记录决定写入与否。事后文字复核沿用 [Y2 口径](../acl2027_idea01_yes_scope_y2/TEXT_CODEBOOK.md)，公开文本与规则标签见[文字表](language_review.csv)。
- combined/ 中的[计划](combined/cases.jsonl)、[轨迹](combined/runs.jsonl)和[逐条表](combined/results.csv)由两个批次归并，不增加模型请求。路径按 combined/ 相对定位。任一 API 请求在相应批次的 requests/ 内查找。在原四款模型的各自有效集不变的前提下，重算全部共同完整题、翻转与家族门槛。所有前导零位串请按文本导入。

## 在项目根目录离线复核

以下命令不调用模型。finish 生成派生文件，包括单模型及合并报告。它先核对原批次哈希和单格日志，再从业务终态及工具事件独立核对三窗口和七张表。

```powershell
$py = './.venv/Scripts/python.exe'
$p = 'autonomous_research/acl2027_idea01_yes_scope_y2_glm'
$m = 'autonomous_research.acl2027_idea01_yes_scope_y2_glm'
& $py -B -X utf8 -m pytest -q $p 'autonomous_research/acl2027_idea01_yes_scope_y2' -o cache_dir=.cache/y2gtests
& $py -B -X utf8 -m "$m.design"
& $py -B -X utf8 -m "$m.status"
& $py -B -X utf8 -m "$m.finish"
& $py -B -X utf8 -m "$m.crosscheck"
& $py -m pytest -q -o cache_dir=.cache/pytest-review
```

## 授权执行历史

如下入口记录本轮实际执行顺序。带 allow-real 的命令在缺少记录时可能消耗额度，仅用于明确授权的真实推理。单独续跑之前，先核实无在途请求、已落地状态和未完成的尝试。来源不明的断点标为 isolated，避免重发。本次 resume 跳过全部 56 个已完成位置，账本哈希未变，没有新增推理请求。默认复核只执行上一节。

```powershell
& $py -B -X utf8 -m "$m.common" --allow-real
& $py -B -X utf8 -u -m "$m.precheck" --allow-real
& $py -B -X utf8 -m "$m.design"
& $py -B -X utf8 -u -m "$m.controller" run --allow-real
& $py -B -X utf8 -u -m "$m.controller" resume --allow-real
```
