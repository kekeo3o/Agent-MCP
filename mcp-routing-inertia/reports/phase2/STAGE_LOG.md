# Phase II 实际阶段记录

日期：2026-12-08。本文件记录已发生的工程与实验阶段，不把排队任务写成已完成结果。

## Stage A

- 检查真实Windows/Python3.11.14/RTX2060 6GB/driver566.36环境，沿用隔离研究venv和项目缓存；未升级PyTorch/Transformers/CUDA。
- 读取旧报告、代码/配置与真实逐样本结果；固定681文件清单。重新计算旧核心统计，而非复制用户给定数字。
- 完整Schema子集411任务、1616非首步（261Repeat/1355Switch）；同源内部探索。旧H5/H6有92.49%实际输入相同，不再作独立历史长度证据。
- 实现R1独立字段预算、R2逐轮融合、R3 JSON记录、长度填充及残留身份审计。先跑8任务pilot，再跑全量。

实际命令：`run_phase2.py preflight --config configs/phase2_full.json`、研究venv `-m pytest -q`、`run_phase2.py exp7 --name pilot_v1 --config configs/phase2_pilot.json`（具体运行名以results目录为准）。

## Stage B

- Exp7 `main_v1`：155136条条件记录，411任务/1616步骤；完成完整8条件×4表示×3router。
- Exp8 `main_v1`：101625条记录，全部1355Switch；真实A/O固定、6频次×4内容对照和同一记录包装。
- Exp9 `main_v1`：37416条记录；native全量，随机映射64固定hash任务、3种子、2菜单视图。
- `routing_inertia.phase2.audit`：实际输入、BM25/BGE特征等价、字段不变性、逐轮保留；未见字段/状态内容随其他条件变化。max检索输入分别406/379/411 tokens。
- `routing_inertia.phase2.control_analysis`：发现长度偏差最大140 tokens，另报≤2 token配对子集及基线可提升空间归一化。低相关代理96/1355次恰为参考工具，未事后排除，不称真负样本。
- 全部294177条主检索记录的Hit/MRR/参考rank由完整排序重新计算，0不一致；21个检索器主端点CI/p重算一致。

实际命令：`run_phase2.py exp7/exp8/exp9 --name main_v1 --config configs/phase2_full.json`，每次后接 `run_phase2.py stats --experiment expN --name main_v1`。独立执行日志及源码/config snapshot在每个结果目录。

## 输入质量发现后的显式敏感性

- BM25不截断：`python -m routing_inertia.phase2.bm25_unbounded`，20固定hash任务77步骤616记录，已完成。与受限主实验分开，不替换主结果。
- 原R3虽然JSON有效，但1205/1616步包含名称片段（2381/2821身份记录非完整名称）。原结果保留，削弱其“格式改善”的解释。
- 新条件 `python -m routing_inertia.phase2.atomic_identity --name atomic_identity_v1`：全量1616步38784记录，I预算不变，完整名称作为原子；1616对A/O hash与原R3相同，1617条身份记录全部为真实完整工具名称。只能容纳约最近一个名称，故仍包含新近性/信息量差异，不称纯JSON效应。
- `python -m routing_inertia.phase2.atomic_analysis` 输出直接配对效应差异；此补充在输入缺陷被发现后预先明确规则，不按效应删选样本，属于探索性而非新确认研究。

## Stage C：真实生成式模型

- 官方Qwen3-1.7B Q8_0 SHA与LFS一致；llama.cpp b6000 CUDA12.4本地运行，thinking关闭、temperature0、seed0。
- smoke_v1中文argv路径失败，0生成；相同模型改相对文件名。smoke_v2实际40输出/28有效，全部保留。明确短ID协议smoke_v3实际40输出/37有效，没有ID修复或静默重试。
- 正式规模仅由吞吐决定，固定100Repeat/200Switch各不同task、8条件×2排列。`run_phase2.py llm --mode formal --name formal_v1 --config configs/phase2_llm_formal.json` 正在/已在独立日志中执行，完成状态以其metrics.json为准。
- 重复/匿名ID迁移、预算敏感性及候选盲普通摘要/状态对照均以独立配置和独立名称排队；只有formal基础分析结束后才执行，不提前写其结果。

## 环境与工程错误

- 整文件模型GET停滞0字节，切换同一官方SHA的HTTP range传输，校验范围、大小和最终官方SHA。没有换模型。
- pandas MultiIndex统计列同名异常改数组聚合，使用保存响应重新统计，不重新生成。
- uv环境没有pip，`pip freeze`失败后通过importlib.metadata固定全部42个包版本，没有安装/修改环境。
- PowerShell把Python logging的stderr包装为NativeCommandError；以Python返回码、metrics、完整execution.log判定运行完成，不把该包装当模型失败。所有stderr日志保留。
- 中间父pytest缓存目录不可写警告不影响10测试通过；最终验证改用本项目内显式cache_dir，不更改目录权限。

最终文档、最终测试及后续实际产出由reports/phase2/VALIDATION.md和run_inventory.json记录。本文件的排队描述不替代这些完成证据。
