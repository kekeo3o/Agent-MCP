# Phase IV验证记录

实际完成：本项目测试58通过；父项目测试10通过（49.06秒，含真实stdio与离线模型传输测试）。所有测试临时目录/缓存位于项目内。测试通过只验证工程约束，不代替科学结论。

## 输入与统计

- 旧100任务pilot、新20协议任务、700步正式面板按task_id不重叠；正式469任务，Cross400任务、Same200匹配任务、Repeat100任务。同任务多个分组不当独立任务。
- 逐条从公开task.batches[:step_id]重建5600个实际输入，全部与冻结jobs逐字一致；目标集合、上一批及全部seen集合逐条比对。未使用目标参数/反馈、未来批次、GTFA或事后助手摘要。
- AO和菜单配对哈希一致，删除身份不重新分配AO预算。两原生tokenizer审计所有dev/formal唯一输入，通过上下文上限；报告压缩Schema视图和历史字段截断，不能称完整工具Schema全量输入。
- 两模型各5138唯一生成、5600评价行，原始归档与本地SHA一致；0非法输出。运行后24个模型文件完整字节SHA逐项通过，不只检查manifest文件本身。独立从原始ID数组复算Hit5与所有组净效应，全部与主分析一致。
- 每步骤内平均背景/排列，然后10000次task-level bootstrap；主家族8项Holm。Same是匹配Cross任务的条件子集。bootstrap区间未作多重校正，探索性比较单列。

## 候选恢复和真实工具

- L0 C/D同一最后槽位、K5不变；真实Schema和前缀SHA保留。稳定子集是显式无变化对照。普通B/E不使用参考标签，C/D为不可部署诊断构造；替代路径与被移除工具必要性unknown。
- L1消息在五菜单组相同，当前目标参数/未来观察均未提供。原生token预算审计在生成前共同排除9状态，保留51任务255实际尝试；结构验证禁用外部Schema引用。没有真实MCP分发，未把参考匹配写成进度成功。
- 真实MCP1.30.0发现14工具，相对路径读写与返回字节一致，错误参数/不存在路径保持官方错误，独立并行调用不消费同批结果，新进程可读原状态，边界拦截通过。
- 确定性公开uppercase工程测试13次真实调用，官方verify返回0；属于工程控制器，不是LLM成功。新60次真实AllTools开发/回归均保留初末sandbox、全文件SHA及官方验证日志，没有自动补写正确内容。
- 10开发/20holdout固定hash，无verifier哈希重复，旧10easy排除。四预算40尝试及停止反馈10尝试均0/10，holdout未执行。旧任务回归1/10，不算新泛化证据。
- 150旧正式trial全部审计，7成功也纳入，调用数与wire计数差异0。旧1.7B缺同期末状态50条，本轮只读恢复的50状态单独标记读取时刻，传输SHA及源result.json哈希全部核验。9条预期产物FileNotFound不再错列基础设施故障，v1/v2审计均保留。

## 复现命令

从mcp-routing-inertia目录使用`.venv/Scripts/python.exe`，设置PYTHONUTF8=1、PYTHONDONTWRITEBYTECODE=1以及项目TEMP/TMP：

```powershell
./.venv/Scripts/python.exe -m routing_inertia.phase4 status
./.venv/Scripts/python.exe -m routing_inertia.phase4.verify_exp19
./.venv/Scripts/python.exe -m pytest -q -o cache_dir=.cache/phase4/pytest
```

实际原始运行入口：`scripts/phase4_preflight.py`、`phase4_fetch_benchmark.py`、`-m routing_inertia.phase4.exp19_prepare`；DGX `phase4_exp19_pipeline.py`（两模型smoke→formal）、`phase4_executor_pipeline.py`（四阶段）、`phase4_stopfeedback_pipeline.py`、`phase4_regression_pipeline.py`、`phase4_l1_pipeline.py`。完整运行须使用各run已保存配置、原始输入和相同模型版本，另选独立run名，不覆盖v1。分析器的run_config保存master研究配置，其中顶层上下文/输出是Exp19默认；执行器和L1实际参数以producer配置、manifest及raw payload为准，全部索引见effective_run_config_index.json，不应将master默认误认为已执行预算。环境和下载错误详见DGX_ENVIRONMENT及各日志。

实际分析入口：exp19_analyze、audit_report、executor_analyze、exp20_visibility、exp20_actions_prepare/analyze、exp19_report、exp20_report。本轮原始结果已固定；分析器在已有目录会拒绝覆盖。复算验证器只读原结果，不重复推理。

## 保留、同步及资源

4963个原PhaseI–III文件、10,142,675,141字节逐项SHA复核，变化0。无git记录则commit=null，以source SHA和snapshot为准。Exp19、旧状态恢复、8B开发、补充开发/回归、L1归档均核对远程manifest SHA再安全导入，本地结果完整。Windows导入遇到长路径，加入仅在canonical边界检查后的长路径前缀后成功；未改系统长路径设置。

JSON Schema分析依赖新装5包，原有包版本变化0，完整闭包锁定。postgres-mcp与Python3.11冲突未安装；Postgres初次configure失败及后续v2成功日志保留。14B局部下载保留，完整权重SHA未通过、未做推理，不伪造结果。

所有本项目GPU服务退出，最终GPU0–15均0MiB，原始核查见final_remote_audit.json。未停止其他用户进程，未删除远程结果。
