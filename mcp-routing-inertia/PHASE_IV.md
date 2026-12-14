# Phase IV 实际交付与复算入口

新增内容均在phase4命名空间，旧Phase I–III保持原样。先读[研究决策](reports/phase4/RESEARCH_FINDINGS.md)和[实验报告](reports/phase4/EXPERIMENT_REPORT.md)。当前决策INCONCLUSIVE，并有重要外部反例：Dynamic Cross身份净效应Qwen+3.125pp、Mistral+6.188pp，而不是预期的净损害。

|内容|实际产物|
|---|---|
|Exp19 两模型完整面板|[结果与统计](results/phase4/exp19/analysis_v1)、各模型formal700_v1原始输入/输出/环境；700步/469任务|
|原150条正式Agent审计|[raw150_v2](results/phase4/exp21_audit/raw150_v2)、13案例；初版保留并记录修订|
|真实AllTools开发与旧任务回归|[原始模型/MCP/状态](results/phase4/exp21_baseline)、[分条件分析](results/phase4/exp21_analysis)|
|Exp20 L0与同K菜单|[自然分布、180菜单状态、替代路径unknown审计](results/phase4/exp20/natural_visibility_v1)|
|Exp20 L1离线动作|[255尝试/51任务、真实生成和结构分析](results/phase4/exp20_l1/analysis_v1)|
|图表|[PNG/PDF](plots/phase4)|
|旧文件与资源验证|[VALIDATION](reports/phase4/VALIDATION.md)、preservation_verification.json、final_remote_audit.json|

真实L2/L3候选恢复、正式Exp21-C、20个新holdout均因AllTools门槛未通过而未运行。14B公开下载未完成，权重没有通过完整官方SHA校验、未推理；本地及DGX断点保留。不能把L1动作匹配、确定性工程控制器或录制反馈当真实Agent任务成功。

在本目录用独立Python3.11环境复算：

```powershell
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:TEMP=Join-Path $PWD '.cache/tmp'
$env:TMP=$env:TEMP
./.venv/Scripts/python.exe -m routing_inertia.phase4 status
./.venv/Scripts/python.exe -m routing_inertia.phase4 verify-exp19
./.venv/Scripts/python.exe -m pytest -q -o cache_dir=.cache/phase4/pytest
```

`verify-exp19`逐条重建真实历史前缀输入，独立从原始候选ID数组复算Hit@5；不需要模型/GPU或网络，不覆盖原实验。分析新增依赖的完整闭包为[requirements-phase4-analysis-lock.txt](requirements-phase4-analysis-lock.txt)，其他依赖沿用现有项目锁文件。安装仅限项目虚拟环境，uv缓存指定项目.cache/phase4/uv。`requirements-phase4-mcp.in`是被Python版本约束拒绝的Postgres候选，**不是可运行依赖入口**，未装入旧环境。

主要实现：`routing_inertia/phase4/exp19_prepare.py`、`exp19_analyze.py`、`verify_exp19.py`、`exp21_audit.py`、`executor_analyze.py`、`exp20_visibility.py`、`exp20_actions_prepare.py`、`exp20_actions_analyze.py`。实际DGX编排、原生推理、MCP控制器和安全导入代码位于`scripts/phase4_*.py`。所有运行使用独立名称并拒绝覆盖既有目录；复现完整原始推理时应另建run名，使用原run保存的配置/源码版本，不能在原v1目录重新生成或篡改响应。

冻结科学参数见[phase4_frozen_v1.json](configs/phase4_frozen_v1.json)。每个实际worker另存完整配置、模型/输入/源码SHA、原始响应、execution.log及终止原因；无git时commit=null。模型源版本、硬件、失败安装/下载尝试和实际命令见对应报告，不把未运行分支包装成完成实验。
