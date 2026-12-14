# Phase III：Server 层级路由研究

新结果在 `results/phase3/`，报告在 `reports/phase3/`，图在 `plots/phase3/`。Phase I/II 原始结果和报告保持不变。入口：[研究判断](reports/phase3/RESEARCH_FINDINGS.md)、[实验报告](reports/phase3/EXPERIMENT_REPORT.md)、[验证记录](reports/phase3/VALIDATION.md)。完成状态以 completion.json 与本地分析 metrics.json 为准。

实际实施：Exp13 有限工具预算与 Server 扩散；Exp14 身份、随机分组、语义匹配与阶段诊断；Exp15 两个预选公开模型家族；Exp16 独立 DynamicMCPBench 与固定100任务8B pilot；Exp17 官方 MCP 文件系统真实任务。Exp18 仅在证据达到门槛时实施，不能冒称缓解成功。P4 独立人工盲审未完成，缺少独立审核者。

Qwen3-8B 与 Mistral-7B-Instruct-v0.3 采用固定官方 revision、FP16、公开本地权重，无训练、无付费模型 API。用户授权 `$DGX_ROOT`，需要时最多8张空闲 GPU；实际用过0、1、2、3、4、6。版本、资源及启动/恢复/停止命令见 [DGX环境](reports/phase3/DGX_ENVIRONMENT.md)。

从本目录运行：

```powershell
$env:PYTHONIOENCODING='utf-8'
$env:TEMP=Join-Path $PWD '.cache/tmp'
$env:TMP=$env:TEMP
./.venv/Scripts/python.exe -m routing_inertia.phase3 status
./.venv/Scripts/python.exe -m routing_inertia.phase3 report
./.venv/Scripts/python.exe -m pytest -q -o cache_dir=.cache/pytest_phase3_final
```

新实验必须使用新运行名；不覆盖旧结果。例如：

```powershell
./.venv/Scripts/python.exe -m routing_inertia.phase3.exp13 --name replication_exp13
./.venv/Scripts/python.exe -m routing_inertia.phase3.exp14 --config configs/phase3_names_audited.json --name replication_names
./.venv/Scripts/python.exe -m routing_inertia.phase3.exp14 --config configs/phase3_groups_fixed.json --name replication_groups
./.venv/Scripts/python.exe -m routing_inertia.phase3.dynamic_external --name replication_dynamic --config configs/phase3_external_dynamic_resource_bound.json
```

仅CPU机器请复制配置改 device=cpu 并使用新缓存命名空间；不静默改变旧条件。下载及固定版本检查在 scripts/phase3_*，先运行对应 prepare 脚本生成 manifest/作业，再同步必要公开数据和代码。SSH 密码由 getpass 临时输入，不保存、不上传整个工作区。远程归档不含模型权重，下载到 `.cache/phase3` 后通过 `scripts/phase3_unpack_remote_results.py` 的路径、类型及已有文件哈希检查导入。

正式生成模型保留同300任务公共面板，扩展500步/300任务。同任务步骤、菜单种子和共享 payload 不当独立任务；Top10外名次未知，不补成11。核心5000次task bootstrap，seed314159，主要家族固定Holm；大量其他比较为探索性。

参考工具匹配、目标Server可见性、真正官方任务成功和安全事件分开。可行参考路径不是唯一正确路径；退出事件也不是净损害或Agent失败。真实执行采用官方 MCP1.30.0 v1 API、新Server进程和恢复副本；Mock/synthetic测试不算公开模型证据。

旧子串替换、随机组ID集合混淆、资源中断与执行协议失败全部保留，机制结论依赖审计修正版本。外部缓存写入偏差见 `reports/phase3/DIAGNOSTIC_TOOL_CACHE_DEVIATION.md`，不作从未外部写入的绝对承诺。

最终15个主要分析运行的6类必需文件、图表成对文件与源代码/模型/输入哈希审计：`./.venv/Scripts/python.exe -m scripts.phase3_closeout`。两个家族各500步正式分析、独立数据及原生Agent50次均已完成并回本地；DGX本项目GPU已释放，原始远程结果保留。P4人工盲审、公开多Server在线任务尚未完成；Exp18因证据门槛未满足而不实施。
