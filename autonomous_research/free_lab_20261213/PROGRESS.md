# 实验账本与恢复入口

2026 年 12 月 13 日。研究对象为工具 Agent、MCP 与交互评估。此次在本地独立目录完成研究，没有更改以前的实验实现、模型权重或结果，没有向外发布。误开的无关采集在用户纠正后已停止，核查时无残留进程，相关数据未参与研究。工作量按论文证据与可推翻的实验衡量，没有让进程空等到指定时长。

## 可直接检查

|材料|完成状态与入口|
|---|---|
|结论与研究方案|[先看选题建议](RESEARCH_RECOMMENDATION.md) · [相互矛盾的论文结果](CROSS_PAPER_SYNTHESIS.md) · [整合阅读版](FULL_RESEARCH_REPORT.md)|
|文献|[版本索引](PAPER_CATALOG.md) · [失败、用户模拟与澄清](reading/READINGS.md) · [MCP 和技能](reading/INTERFACES.md) · [直接竞争](reading/FALLBACK_CRITIQUE.md) · [反方评审](reading/RED_TEAM.md)|
|写入后的替代方案|[零售重放](repair/REPORT.md) · [简单规则](repair/BASELINES.md) · [航空复核](airline/REPORT.md) · [审批证据](revision/REPORT.md)|
|检索与服务端执行|[真实排序、错置和交叉执行](rank/REPORT.md) · [来源分析](substitutes/REPORT.md) · [相反操作条件](effects/DESIGN.md)|
|远离最初假设的负结果|[MultiWOZ](dialogue/REPORT.md) · [购物行为](price/REPORT.md) · [真实演示的时序](revision/HUMAN_TRACES.md)|

## 运行条件

生成式 Agent 的表现均来自已发布的基准运行。本机推理只有已缓存的 BGE-small 英文文本嵌入，CPU、离线、safetensors。没有新增生成模型请求，没有使用 GPU。实验不需要 API Key。工具实跑仅操作本机虚拟数据库。价格、对话和 Benchmark 源文件来自公开项目，未调用真实交易接口。人类对照 TAU-USI 需账户并同意披露信息，未申请访问。

研究目录依赖当前工作区内几个只读的既有资源。AppWorld 使用独立环境和固定版本；τ² 使用先前的归档、固定代码和环境；本地嵌入器来自此前路由项目。将目录单独拷到空机器时需另备这些资源。AppWorld 官方数据及其派生内容只供本地核查，公开分发前遵守官方 bundle 的加密和许可要求。[项目说明](https://github.com/StonyBrookNLP/appworld)。不要把本研究目录整体公开上传。

## 共享副本的离线核对

在仓库根目录运行 `./.venv/Scripts/python.exe -B -X utf8 autonomous_research/free_lab_20261213/sharing/check.py` 可核对归档选段及统计，不需要本机的原始缓存。参见[证据、版本与未纳入项](../../review/FREE_LAB_EVIDENCE.md)。下方是原研究工作区的完整复核流程，依赖本机缓存。

## 从工作区根目录复核

以下是 PowerShell 命令。先做无网络的数据和文件校验，后续为按需重算。用 -B 避免向早期项目写入字节码。多数重算会重新生成本研究目录下的同名汇总，做新实验请先保留本次快照。

```powershell
$d = 'autonomous_research/free_lab_20261213'
$py = './.venv/Scripts/python.exe'
$rank = './mcp-routing-inertia/.venv/Scripts/python.exe'
$tau = './autonomous_research/information_fidelity/exp1_inspect/.venv/Scripts/python.exe'
& $py -B -X utf8 "$d/verify.py"
& $py -B -X utf8 "$d/revision/check_reports.py"
& "$d/substitutes/.v013/Scripts/python.exe" -B -X utf8 "$d/substitutes/checks.py"
```

### 退款和其他失败写入

```powershell
& $py -B -X utf8 "$d/repair/trace.py"
& $tau -B -X utf8 "$d/repair/replay.py"
& $tau -B -X utf8 "$d/repair/alternative.py"
& $py -B -X utf8 "$d/repair/twins.py"
& $py -B -X utf8 "$d/repair/check.py"
& $py -B -X utf8 "$d/airline/fetch.py"
& $py -B -X utf8 "$d/airline/audit.py"
& $py -B -X utf8 "$d/repair/guard.py"
```

trace 读取冻结清单，缺少本地归档时取固定 GitHub blob。check 首次需额外任务版本。replay 与 alternative 禁外部网络，使用本机固定 τ² evaluator。评审侧的人工标签保留原判，程序只核对索引和回执。详见[独立复核步骤](revision/REPORT.md)。历史环境的完整服务快照不可用，不能把重放说成重新采样。

### 工具检索与隔离执行

```powershell
& "$d/substitutes/.v013/Scripts/python.exe" -B -X utf8 "$d/effects/probe.py"
& $rank -B -X utf8 "$d/rank/retrieve.py"
& $rank -B -X utf8 "$d/rank/analyze.py"
& $rank -B -X utf8 "$d/rank/identity.py"
& $rank -B -X utf8 "$d/rank/headers.py"
& $rank -B -X utf8 "$d/rank/paired.py"
```

完整 AppWorld 环境重建与两个版本对照见[子实验报告](substitutes/REPORT.md)。probe 对已有成功完成评估的格子会跳过，首次六个解析异常已经改用真实嵌套字段重测，异常副本仍在 initial_errors。重新实跑需在独立副本复现，保留原有矩阵。附加的身份替换只送入本地检索器，未经提交给 AppWorld。

### 众包对话和检索资料

```powershell
foreach ($file in 'check','nc','script_vs_fields','follow','train_index') {
    & $py -B -X utf8 "$d/dialogue/$file.py"
    if ($LASTEXITCODE -ne 0) { throw $file }
}
& $py -B -X utf8 "$d/build.py"
& $py -B -X utf8 "$d/verify.py"
```

MultiWOZ 首次取 GitHub 压缩文件并校验 Git blob。NCUser 读取指定公开 JSON 和源码文本，不执行下载的项目。全仓库树被截断，另用完整子树验证目标列表，训练轨迹只查一级目录名。[WebMall 的复核命令](price/REPORT.md)另列。PDF 索引脚本 reading/library.py 使用本目录忽略缓存中的 PyMuPDF 1.26.5，接收 arXiv 或 ACL Anthology 标识符。build.py 合并报告和文献索引，不发网络请求。

## 测试与边界

* 原工程执行 `./.venv/Scripts/python.exe -m pytest -q` 通过 10 项，默认 pytest 缓存目录无写权限，出现一条警告。另设本目录缓存后再次通过 10 项，无该警告。这些测试只覆盖原工程。研究数据另由 verify.py、官方评分器及独立脚本核对。
* 同批四次运行不能当四个新任务。归档匹配不是随机干预，固定评分目标调整不是新对话。没有声称改进模型排名、复现他人模型训练、通过 ACL 的新颖性审查或估计真实用户发生率。
* 当前最大缺口是与 82、83、航空 21 对应的独立人类记录。没有这项证据之前，最合适的下一步是验证案例是否迁移及确认成本，详见[研究建议](RESEARCH_RECOMMENDATION.md)。
