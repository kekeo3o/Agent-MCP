# Phase II：身份信息与任务状态的机制探索

本阶段复用 Phase I 的真实 MCP-Atlas 数据、完整工具Schema和BGE缓存，原有报告及结果保持原样。研究对象是 reference-tool matching；没有训练、付费推理或真实Agent执行。预设设计在 [RESEARCH_PLAN_PHASE2.md](RESEARCH_PLAN_PHASE2.md)，所有同源结果属于内部探索。

Schema-name匹配不等于自然语言描述完整：411任务中296个任务的候选描述全部非空，115个任务含真实null/空描述，主结果使用实际可用字段，另作完整描述子集分析，未编写缺失描述。详见 [数据质量补充](reports/phase2/DATA_QUALITY_SUPPLEMENT.md)。早期pytest临时目录偏差及后续修正单列在 [验证报告](reports/phase2/VALIDATION.md)。

## 运行环境

Windows、Python3.11.14、RTX2060 6GB。使用本目录 `.venv/Scripts/python.exe`；父项目的MCP1.30.0环境独立。Phase II没有升级现有PyTorch/Transformers。直接及传递包版本保存在 `requirements-phase2-lock.txt`，模型/数据revision、运行时及源码SHA见每个run的 `run_config.json` 和 `source_snapshot/`。工程没有Git仓库，commit为null并以源码哈希留证。

如需重建研究虚拟环境，在父目录运行已有uv：

```powershell
$env:UV_CACHE_DIR = "$PWD/mcp-routing-inertia/.cache/uv"
./.bootstrap/bin/uv.exe venv mcp-routing-inertia/.venv --python .venv/Scripts/python.exe
./.bootstrap/bin/uv.exe pip sync mcp-routing-inertia/requirements-phase2-lock.txt --python mcp-routing-inertia/.venv/Scripts/python.exe --extra-index-url https://download.pytorch.org/whl/cu124
Set-Location mcp-routing-inertia
```

已有虚拟环境无需重建。uv环境不带pip是正常情况；依赖使用uv维护，不要调用系统Python或修改CUDA。

## 复现命令

以下命令从本子项目目录运行。实际已使用的运行名禁止覆盖；复现实验用新名字，并在相应stats命令中保持一致。最终报告模块读取本次规范运行名 `main_v1`、`formal_v1` 等；它是本次结果包的生成器，新名字的逐样本结果和stats可以独立分析，不应覆盖原包。

```powershell
$env:PYTHONIOENCODING='utf-8'
$phase2Temp = Join-Path $PWD '.cache/tmp'
New-Item -ItemType Directory -Force $phase2Temp | Out-Null
$env:TEMP = $phase2Temp
$env:TMP = $phase2Temp
./.venv/Scripts/python.exe scripts/phase2_setup.py
./.venv/Scripts/python.exe run_phase2.py preflight --config configs/phase2_full.json
./.venv/Scripts/python.exe -m pytest -q --basetemp .cache/tmp/manual_pytest -o cache_dir=.cache/pytest_phase2_research
./.venv/Scripts/python.exe run_phase2.py exp7 --name new_factorial --config configs/phase2_full.json
./.venv/Scripts/python.exe run_phase2.py stats --experiment exp7 --name new_factorial --config configs/phase2_full.json
./.venv/Scripts/python.exe run_phase2.py exp8 --name new_repetition --config configs/phase2_full.json
./.venv/Scripts/python.exe run_phase2.py stats --experiment exp8 --name new_repetition --config configs/phase2_full.json
./.venv/Scripts/python.exe run_phase2.py exp9 --name new_identity --config configs/phase2_full.json
./.venv/Scripts/python.exe run_phase2.py stats --experiment exp9 --name new_identity --config configs/phase2_full.json
./.venv/Scripts/python.exe run_phase2.py llm --mode smoke --name new_smoke --config configs/phase2_llm_formal.json
./.venv/Scripts/python.exe run_phase2.py llm --mode formal --name new_formal --config configs/phase2_llm_formal.json
```

正式规模由配置及已完成smoke吞吐决定，配置的 `llm.smoke_run` 指定吞吐来源。面板与smoke任务分离；没有用匹配率选择正式规模。本次实际为100Repeat+200Switch、每任务一个步骤、8条件×2排列，共4800次生成。

```powershell
./.venv/Scripts/python.exe -m routing_inertia.phase2.followups --config configs/phase2_controls.json --mode repetition --name new_llm_repetition
./.venv/Scripts/python.exe -m routing_inertia.phase2.followups --config configs/phase2_controls.json --mode identity --name new_llm_identity
./.venv/Scripts/python.exe -m routing_inertia.phase2.llm_sensitivity --config configs/phase2_sensitivity.json --name new_sensitivity
./.venv/Scripts/python.exe -m routing_inertia.phase2.state --config configs/phase2_state.json --name new_state
./.venv/Scripts/python.exe -m routing_inertia.phase2.bm25_unbounded --config configs/phase2_unbounded.json --name new_unbounded
```

Followup配置可指定 `controls.formal_run`；state和预算敏感性以本次formal_v1固定面板为内部对照，不是独立任务。`scripts/phase2_followup_queue.py` 是本次已运行正式任务的依赖队列，不是通用批处理：只在formal_v1全部4800次及基础分析结束后才执行条件性后续；它不重跑正式模型。

本次规范结果包可在不生成新响应的情况下重新审计/分析：

```powershell
./.venv/Scripts/python.exe -m routing_inertia.phase2.audit
./.venv/Scripts/python.exe -m routing_inertia.phase2.control_analysis
./.venv/Scripts/python.exe run_phase2.py reports --config configs/phase2_full.json
./.venv/Scripts/python.exe -m routing_inertia.phase2.validation
```

不要运行Phase I的finalize/validate覆盖其旧报告。Phase II验证器将父项目测试的临时目录也固定在本子项目 `.cache/tmp`。

## 本地生成式模型

官方Qwen3-1.7B Q8_0 GGUF，revision90862c4b9d2787eaed51d12237eafdfe7c5f6077；llama.cpp b6000 CUDA12.4 Windows发布包，commit4762ad73。模型SHA与官方LFS核验，runtime ZIP记录官方asset digest，路径解压检查防止逃出项目。`scripts/phase2_setup.py` 可验证现有文件或下载固定版本，`phase2_range_download.py` 支持相同官方模型分段恢复。没有执行下载的benchmark代码或工具返回指令。

只在127.0.0.1:18765使用推理服务，不发送到远程API，不继承模型密钥环境变量。temperature0、seed0、thinking关闭、context4096；参数保存在配置。llama服务工作目录是项目缓存，模型使用ASCII相对文件名以绕过旧Windows argv中文路径问题。测试中不访问外部LLM。

输出缓存key包含完整payload（含菜单排列、随机ID）、模型revision和runtime配置；无效输出也缓存，无静默重试。原始输入/输出与映射逐条保存。输入超长单列错误，无目标参数、GTFA或未来轨迹进入prompt。下载缓存位于 `.cache/phase2`，不清理工作区外文件。

## 结果与报告

`results/phase2/exp7..exp11` 保存run_config、逐样本排序/生成、summary、metrics、bootstrap和执行日志；表的行数是条件重复数，不是独立样本数。`reports/phase2/audits` 保存实际模型输入hash、字段不变性、逐轮保留、长度偏差、身份残留及等价矩阵。`plots/phase2` 为真实结果的PNG/PDF。

阅读入口：[研究判断](reports/phase2/RESEARCH_FINDINGS.md)、[实验报告](reports/phase2/EXPERIMENT_REPORT.md)、[机制分析](reports/phase2/MECHANISM_ANALYSIS.md)、[生成式模型报告](reports/phase2/LLM_ROUTER_REPORT.md)、[验证](reports/phase2/VALIDATION.md)。案例全文位于 `reports/phase2/cases` 和 `state_cases`，仅用于本地审查。Exp12只读调查及后续隔离方案单列，不能把通用Qwen Router称作者ACE-Router。
