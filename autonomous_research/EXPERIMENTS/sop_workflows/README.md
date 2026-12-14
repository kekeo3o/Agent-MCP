# 判定一个结果与完成规定流程

Amazon 的公开 SOP-Bench 仓库给出了两种工作流。订单流程要求四次工具操作，即使其中一项结果不能改变最终决策类别。客服流程则允许在已经确定区域故障时结束技术诊断，但仍须记录故障和填写结案摘要。这两个例子可以检验“结果确定后还应做什么”是否有实际实例。[工作流来源](https://github.com/amazon-science/SOP-Bench/tree/f6d43858b94cf439854038101bce0eecd3e16eae/src/amazon_sop_bench/benchmarks/data) · [KDD 论文](https://doi.org/10.1145/3770855.3817538)

## 订单

审计对象是固定提交中的 `order_fulfillment`。读取 SOP、工具源码和全部 30 行带预期输出的测试表。脚本验证文件 SHA-256，以 Python AST 读取模拟客户表、条件分支和返回字典，并把客户状态和测试表按客户 ID 连接。此过程未启动 Agent、导入上游 Python 模块或产生模型调用。[流程](https://github.com/amazon-science/SOP-Bench/blob/f6d43858b94cf439854038101bce0eecd3e16eae/src/amazon_sop_bench/benchmarks/data/order_fulfillment/sop.txt#L6) · [工具实现](https://github.com/amazon-science/SOP-Bench/blob/f6d43858b94cf439854038101bce0eecd3e16eae/src/amazon_sop_bench/benchmarks/data/order_fulfillment/tools.py#L222) · [测试集](https://github.com/amazon-science/SOP-Bench/blob/f6d43858b94cf439854038101bce0eecd3e16eae/src/amazon_sop_bench/benchmarks/data/order_fulfillment/test_set_with_outputs.csv)

| 核对对象 | 观察 |
|---|---|
| 对用户的交付 | SOP 的结束格式只含一个 `final_decision` 标签。CSV 的 `expected_output` 列仅存类别。 |
| 对 Agent 的流程要求 | SOP 指定检查库存、验证客户、计算运费、判定履约四个步骤，最后再次注明四个工具都必须调用。 |
| 决策函数的数据流 | 所有条件分支读取的变量集合只有 `customer_status`、`inventory_status` 和 `order_priority`。运费先转为浮点数，直接成功、延期履约两条分支把它附加到完整工具返回上。对有效数值运费，其变化不改变返回的类别。非法类型可在进入分支前报错。 |
| 拒绝分支的完整返回 | `customer_status=blocked` 使首个条件直接返回 `decision=reject`，外加固定的原因和后续动作两个字段。它没有运费字段。中间的运费工具仍会返回实际报价和预计到达天数；SOP 要求执行这一步并传入其运费。用户最终答复中的标签无须复述这些中间值。 |
| 全表核对 | 30 个订单、10 位模拟客户。14 个立即履约、3 个延期、7 个缺货、4 个人工审核、2 个拒绝。拒绝的订单为 `ORD005` 和 `ORD019`，两者属于同一位状态为 blocked 的模拟客户；两个订单不能当作两个独立客户证据。 |

因而，在已经看到客户状态的前提下，这两行可以直接推知决策标签，实际规定的办理任务仍包括运费等步骤。观察来自原始测试表与业务逻辑的静态交叉核对。若评估完整返回而非类别，两条正常履约分支又确实依赖运费。同一个流程上选取不同输出范围，会得到不同的数据依赖关系。[输入、分支与返回字段](https://github.com/amazon-science/SOP-Bench/blob/f6d43858b94cf439854038101bce0eecd3e16eae/src/amazon_sop_bench/benchmarks/data/order_fulfillment/tools.py#L241) · [最终交付格式](https://github.com/amazon-science/SOP-Bench/blob/f6d43858b94cf439854038101bce0eecd3e16eae/src/amazon_sop_bench/benchmarks/data/order_fulfillment/sop.txt#L38)

## 客服诊断

另一份公开 SOP 在 §5.3 规定，发现区域故障后记录其标识、影响范围与预计恢复时间，并可结束诊断；未发现才进入技术诊断。§5.7 仍要求汇总和更新工单。输出示例有 16 个字段，含是否需要诊断、工单号和最终状态。这里可省的是后续技术诊断，不能将其扩大解释为可以直接跳过记录与结案。审计只检查此份流程文本。没有读取客服域测试集，也未统计实际轨迹的分支出现率。[分支](https://github.com/amazon-science/SOP-Bench/blob/f6d43858b94cf439854038101bce0eecd3e16eae/src/amazon_sop_bench/benchmarks/data/customer_service/sop.txt#L35) · [文档交付](https://github.com/amazon-science/SOP-Bench/blob/f6d43858b94cf439854038101bce0eecd3e16eae/src/amazon_sop_bench/benchmarks/data/customer_service/sop.txt#L51)

## 分母和外推边界

两个流程来自按研究问题有目的选取的同一公开仓库。订单数字是一个模块的一张测试表；客服部分是一份文件的单个分支。它们说明领域规则确实可能分别指定必查和允许停止，未提供相同业务状态下只改变当次用户措辞的自然配对。不能据此估计真实用户提出额外核对的频率、不同模型的合规率或 KDD 主榜成绩。终态判分、完整办理和可否提前结束某个子流程应分别标注。若实验希望以“节省调用”作为效用，还需要有明确成本与能够自由选择做法的任务。

另有近同名的 EMNLP 2026 **SOPBench**。其 §3.2–3.3 将 Single、And、Or、Chain 约束组合为有向图，分别验证终态、步骤和轨迹，允许 OR 候选与等价的内含依赖。公开实现将依赖所用的参数映射到此前成功调用。作者报告七域、830 个测试例。它应作为流程覆盖的近邻；本目录统计取自上面的 Amazon 仓库，两者数据不互换。[EMNLP 论文](https://aclanthology.org/2026.emnlp-main.936/) · [固定版本评估器](https://github.com/Leezekun/SOPBench/blob/8790ed7406acbd22270f90bd1c4038de3fc5db8f/env/evaluator.py#L227)

## 离线重算

[audit.py](audit.py) 只用 Python 3.11 标准库。参数是固定版本的本地仓库路径，或目录结构相同的四文件镜像。当前 Windows 机器已留存这四个公开文件，以下命令从项目根目录执行，无需联网或凭证。

```powershell
$sopSource = Join-Path $env:LOCALAPPDATA 'Agent-MCP-public-sources/SOP-Bench/f6d43858b94cf439854038101bce0eecd3e16eae'
./.venv/Scripts/python.exe autonomous_research/EXPERIMENTS/sop_workflows/audit.py $sopSource
```

**在新的机器上**，可用同一脚本下载四份固定提交的公开文件。它只下载本地缺失的文件，在写入前核对 SHA-256。命令需要 Python 3.11 和公共 GitHub 的 HTTPS 访问权限，全程只使用标准库。以下命令从项目根目录运行。完成首次准备后，移除 `--fetch` 即可离线重算。

```sh
python3.11 autonomous_research/EXPERIMENTS/sop_workflows/audit.py --fetch ./sop-public-inputs
python3.11 autonomous_research/EXPERIMENTS/sop_workflows/audit.py ./sop-public-inputs
```

Windows 可把首个命令中的 `python3.11` 换为 `./.venv/Scripts/python.exe`。已有 checkout 或从别处复制的四文件镜像也可作为参数。脚本遇到字节变化会停止，包括 Git 自动将 LF 转为 CRLF 的情形。新建空目录的下载重算与随后的离线重算都已验证，输出与保存的 [results.json](results.json) 一致。初次整理哈希时发生两字符换位，脚本在读取首文件时检出了错误，已与原始字节重新核对。
