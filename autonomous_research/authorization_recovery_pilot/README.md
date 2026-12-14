# ARP-01 · 工具拒绝后，哪些决定要重问

[预先登记](EXPERIMENT_PLAN.md) · [实验进度](PROGRESS.md) · [两域筛选](phase1/SELECTION.md) · [银行筛选](banking/SELECTION.md) · [资源检查](phase0/preflight.json)

所有文件从仓库根目录定位。受控业务均在隔离的模拟环境执行。公开轨迹、受控实验和离线测试分别统计。

## 最终交付

**本轮 NO-GO。** [中文执行摘要](EXECUTIVE_SUMMARY.md) · [结果和五张图](RESULTS.md) · [失败与反例](FAILURE_CASES.md) · [选题判断](RESEARCH_RECOMMENDATION.md) · [新颖性](NOVELTY_ASSESSMENT.md) · [数据说明](DATASET_CARD.md)

|阶段|材料|
|---|---|
|0|[可行性](phase0/PRIOR_WORK_AND_FEASIBILITY.md)、[六篇查新](phase0/RELATED.md)、[作者守卫复现范围](phase0/GUARD_CHECK.md)|
|1|[两域历史样本](phase1/PHENOMENON_REPORT.md)、[争议](phase1/DISAGREEMENTS.md)、[银行独立归档](banking/REPORT.md)|
|2|[设计与原生回执](phase2/EXPERIMENT_DESIGN.md)、[机制结果](phase2/MECHANISM_REPORT.md)、[更正和代码限制](phase2/ERRATA.md)|
|3|[120 条原始记录](phase3/RAW_TRAJECTORIES/)、[逐次计量](phase3/TRIALS.csv)、[同模型同任务配对](phase3/paired.csv)、[输入对照](phase3/equal_input.csv)、[敏感性](phase3/sensitivity.json)、[汇总](phase3/summary.json)|

## 离线复算

根目录 Windows PowerShell，复用 Python 3.11 环境。命令默认只核对既有输出，不调用模型。核验主清单时不要额外把笔记放在实验目录内。

```powershell
$d = 'autonomous_research/authorization_recovery_pilot'
$py = './.venv/Scripts/python.exe'
& $py -B -X utf8 "$d/run.py"
& $py -B -X utf8 "$d/phase1/screen.py" --check
& $py -B -X utf8 "$d/phase1/score.py"
& $py -B -X utf8 "$d/phase0/guard_probe.py"
& $py -B -X utf8 "$d/phase0/guard_binding.py"
& $py -B -X utf8 "$d/natural_compare.py"
& $py -B -X utf8 "$d/analyze.py"
& $py -B -X utf8 "$d/sensitivity.py"
& $py -B -X utf8 "$d/figures.py"
& $py -B -X utf8 "$d/verify.py"
& $py -m pytest -q "$d/test_pilot.py" -o cache_dir=.cache/pytest-review
& $py -m pytest -q -o cache_dir=.cache/pytest-review
```

本机还可运行以下命令。运行原工具需先有 [exp1_inspect](../information_fidelity/exp1_inspect/REPORT.md) 已锁定的 .venv 与 cache/native。完整银行归档未分发，恢复方法见银行报告。核对程序只读既有数据，重放会在隔离进程中创建新的内存状态。

```powershell
& $py -B -X utf8 "$d/design.py"
& $py -B -X utf8 "$d/simple_control.py"
& $py -B -X utf8 "$d/banking/audit.py"
& $py -B -X utf8 "$d/verify.py" --replay
```

## 原推理入口

本轮已经实际执行，无需重新发请求。推理版本固定在 e3f6591258e7b82c46a76775e0357f12d1a406f0，配置见 [config.json](config.json)，实际选模与版本见 [pilot.json](phase3/pilot.json)、[batch.json](phase3/batch.json)。启动命令为 `& $py -B -X utf8 "$d/run.py" --allow-real --stage pilot`，验收两条后再用 `--allow-real --stage batch`。已写入的批次不能原地覆盖。新真实实验需单独授权、使用新的目录和预算，先处理已知协议问题。现有代码是该实验快照。
