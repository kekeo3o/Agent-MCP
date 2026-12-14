# 独立家族的反例：公开适配可以保留全部问题文本

固定 SWE-bench Verified 的 500 个实例、Harbor 和 Inspect Evals 各自的一版适配源码，并检查 Harbor 注册表指向的真实产物。默认 Inspect 路径取 problem_statement 后加固定前缀。Harbor 模板只有问题占位符，渲染时去两端空白、公共缩进并保证末尾换行。额外替换的仓库等占位符理论上也可能出现在用户文本中，复算采用了原渲染次序。[Inspect Evals 固定源码](https://github.com/UKGovernmentBEIS/inspect_evals/blob/463b5bd38e1b2c537a9ba771770912e248cc5882/src/inspect_evals/swe_bench/swe_bench.py) · [Harbor 固定适配器](https://github.com/harbor-framework/harbor/tree/c8fa3b9484c7497b030bbde44b03721c87549c4c/adapters/swebench) · [源数据版本](https://huggingface.co/datasets/SWE-bench/SWE-bench_Verified/tree/78f471bf655a3137b2e8a75af1501690ec009ec3)

| 配对对象 | n | 逐字相等 | 去共同缩进及两端空白后相等 |
|---|---:|---:|---:|
| Inspect 默认适配，扣固定前缀，按源码重建 | 500 | 500 | 500 |
| Harbor，按源码重建 | 500 | 147 | 500 |
| Harbor 的真实发布文件，预定 ID 哈希样本 | 24 | 8 | 24 |

真实文件 24/24 与重建版本完全逐字一致。Inspect 这一行按源码加固定前缀后又剥离，计数由规则保证，未用 Inspect 跑 500 个实例。三行是同一题库上的两种适配和一个实物抽检，分母不能相加。“SHA 不同”会把大量格式差异当异常。这里仅验证问题输入，不涉及环境状态、系统提示、动作菜单或判分语义。Harbor 自己也有多个运行条件下的 parity 验证；本文没有复现其任务执行。[协议](PROTOCOL.md) · [带逐题 URL 的记录](results.json) · [含源码指纹的复算脚本](check.py)
