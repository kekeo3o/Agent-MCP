# ARC-AGI-2 的合法拆题对照

**Harbor 把 120 个公开 puzzle 的 167 个测试目标分别发布为任务，保留了所抽查的全部示范对、当前目标输入与对应的目标答案。** 同一 puzzle 的其他测试输入出现在源 JSON 中，抽查的单 case 题面没有展示这些兄弟输入。ARC Prize 原生推理入口也按单个测试输入发起预测。因此，从源数据文件到独立产物发现输入数量变化，不能直接推断相对于原生推理少了必需信息。论文附录已公开说明这项拆分。[Harbor Adapters 附录 D.6](https://arxiv.org/html/2609.04298v1) · [适配器文档](https://github.com/harbor-framework/harbor/blob/c8fa3b9484c7497b030bbde44b03721c87549c4c/adapters/arc_agi_2/README.md)

## 全量源数据核验

读取 ARC Prize 官方 evaluation 目录的 120 个 JSON，并将其有序 train 输入、train 输出、test 输入、test 输出逐列与 Harbor 适配器所用 Hugging Face 数据集的固定版本比对。120/120 任务 ID 及四组有序网格完全相同。此处仅统计公开 evaluation，未使用私有评测数据，也未运行模型。[官方数据快照](https://github.com/arcprize/ARC-AGI-2/tree/f3283f727488ad98fe575ea6a5ac981e4a188e49/data/evaluation) · [适配器数据源](https://huggingface.co/datasets/Ardea/arc_agi_v2/tree/616678d4e506955807bbb77e9ea7238734ffc120)

| 每 puzzle 的测试输入数 | Puzzle 数 | 展开后的 case 数 |
|---:|---:|---:|
| 1 | 75 | 75 |
| 2 | 43 | 86 |
| 3 | 2 | 6 |
| 合计 | **120** | **167** |

## 对实际发布物的抽查

在上述三个层中分别按 puzzle ID 的 SHA-256 排序取前两个，检查这些 puzzle 的全部 case。共六个 puzzle、十二个 case，其中三测试输入层的两个 puzzle 都入选。审查 `instruction.md`、`tests/expected.json`、`tests/verify.py` 和 `environment/Dockerfile`，不运行下载的代码。[发布目录](https://github.com/laude-institute/harbor-datasets/tree/86723674f04e4209ac479d0fb75d9d9f44b4377e/datasets/arc_agi_2) · [每份产物与网格哈希](results.json)

| 对照项 | 实测 |
|---|---:|
| 按固定适配器格式重建的单 case 题面与实际发布字节相同 | 12/12 |
| 从题面独立解析的有序示范对与源题一致，重复展示按 case 计数 | 32/32 对 |
| 当前 test 输入与源题对应位置一致 | 12/12 |
| 发布 verifier 侧的期望网格与源题位置对应输出一致 | 12/12 |
| 原题其他 test 输入作为完整网格出现在当前展示内容 | **0/16 次** |
| 当前目标答案与展示的任一完整网格恰好相同 | 0/12 |

“16 次”指逐 case 计数：同一 puzzle 每个被检查 case 有若干兄弟 test 输入。核验搜索了当前 test 输入和所有示范的输入输出；模板精确复建也排除了额外未解析的文字块。实际 verifier 与模板带有不同注释、空白和排版，逐个检查判定函数 `grids_equal` 除 docstring 外的语句 AST；十二份均相同。判定比较网格行数、行长度及每格值。发布的 Dockerfile 在去注释与空行后也都与模板一致。[检查程序](check.py) · [判定函数模板](https://github.com/harbor-framework/harbor/blob/c8fa3b9484c7497b030bbde44b03721c87549c4c/adapters/arc_agi_2/src/arc_agi_2/task-template/tests/verify.py)

## 数据文件、原生题面与计分粒度

原始 JSON 中，示范与一个或多个测试样例归属同一 puzzle。ARC Prize 的公开数据文档允许测试者查看示范及测试输入。对于模型运行，应另外检查实际提示构造。固定版本的 ARC Prize 原生 `main.py` 遍历 `test_input_pairs`，将当前单个 `pair_input_obj` 与训练示范传给 `convert_task_pairs_to_prompt`。Harbor README 指向的 parity fork 也有相同调用路径；这里核验的是所列快照，不反推论文当时运行的未记录分支状态。[原始数据说明](https://github.com/arcprize/ARC-AGI-2/blob/f3283f727488ad98fe575ea6a5ac981e4a188e49/readme.md) · [原生模型入口](https://github.com/arcprize/arc-agi-benchmarking/blob/82d20e6859f5e1bf7ebca20870d74d6929d9714f/main.py) · [parity fork](https://github.com/Ji-Pengliang/arc-agi-benchmarking/blob/71aee894b76745087ac1368244e46c978d4ada6d/main.py)

Harbor 为这个适配器单独提供了 puzzle 聚合方法：对同一测试对的多次尝试取任一通过，再算 puzzle 内测试对通过比例，最后按 puzzle 等权平均。将所有 case 直接平均会让多 test 的 puzzle 权重变大。本检验只确认材料结构和当前目标判定；没有比较模型得分、任务难度、耗时或 parity。[适配器计分代码](https://github.com/harbor-framework/harbor/blob/c8fa3b9484c7497b030bbde44b03721c87549c4c/adapters/arc_agi_2/src/arc_agi_2/utils.py)

从 Agent-MCP 根目录执行以下命令可复查。源文件与抽样产物已缓存，程序先读取缓存、缺项才访问固定版本地址。

```powershell
.\mcp-routing-inertia\.venv\Scripts\python.exe autonomous_research/EXPERIMENTS/port_control/arc/check.py
```
