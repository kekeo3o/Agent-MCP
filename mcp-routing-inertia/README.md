# History-Induced Routing Inertia

独立的、无需训练的公开数据 reference-tool retrieval 研究。父目录的 `mcp_security_lab` 是另一套 synthetic MCP 安全实验，本子项目不修改其依赖、不使用其虚构任务作为研究数据。运行 BGE 是本地 embedding 推理，不调用任何付费 API，也不执行下载轨迹中的工具、代码或指令。

## 当前执行计划与证据

见 [RESEARCH_PLAN.md](RESEARCH_PLAN.md)。实际数据画像在 `results/exp0/dataset_profile.json`。报告位于 `reports/`，逐样本结果在 `results/`，图表同时输出 PNG / PDF 到 `plots/`。只有实际完成的 run 才有 `metrics.json`；失败/中断不算安全结果或成功实验。

实际完成：Exp0、Exp1、Exp2、Exp3、Exp4、Exp5；核心完整运行是 `results/atlas_full_v2/`，辅助是 `results/toolret_full/`。核心398520条条件记录不等于独立样本数；基础数据是496个任务/2401个批次，完整schema子集411个任务/2027个批次。24个真实案例、4536组任务bootstrap和全部排名均已保存。H5的Switch排名惯性事件存在，但平均检索下降未获跨检索器支持；Exp6未开展。先读 [研究发现](reports/RESEARCH_FINDINGS.md)、[实验报告](reports/EXPERIMENT_REPORT.md)、[数据报告](reports/DATASET_REPORT.md)、[验证](reports/VALIDATION.md)。

## Windows / Python 3.11 复现

所有命令从本子项目目录运行，明确使用 `.venv/Scripts/python.exe`。首次创建环境可从父项目运行：

```powershell
$env:UV_CACHE_DIR = "$PWD/mcp-routing-inertia/.cache/uv"
./.bootstrap/bin/uv.exe venv mcp-routing-inertia/.venv --python .venv/Scripts/python.exe
./.bootstrap/bin/uv.exe pip sync mcp-routing-inertia/requirements.lock.txt --python mcp-routing-inertia/.venv/Scripts/python.exe --extra-index-url https://download.pytorch.org/whl/cu124
Set-Location mcp-routing-inertia
```

```powershell
$env:PYTHONIOENCODING = 'utf-8'
./.venv/Scripts/python.exe scripts/environment.py
./.venv/Scripts/python.exe bootstrap_download.py
./.venv/Scripts/python.exe run.py profile
./.venv/Scripts/python.exe -m pytest -q
./.venv/Scripts/python.exe run.py history --config configs/pilot.json --run-name atlas_pilot
./.venv/Scripts/python.exe run.py history --config configs/full.json --run-name atlas_full_v2
./.venv/Scripts/python.exe scripts/audit_model_inputs.py --run-name atlas_full_v2
./.venv/Scripts/python.exe run.py analyze --config configs/full.json --run-name atlas_full_v2
./.venv/Scripts/python.exe run.py toolret --config configs/full.json --run-name toolret_full
./.venv/Scripts/python.exe scripts/audit_documents.py
./.venv/Scripts/python.exe scripts/audit_toolret_labels.py
./.venv/Scripts/python.exe scripts/validate.py
./.venv/Scripts/python.exe scripts/finalize.py
```

以上是已执行运行的名称。已有run禁止覆盖；复现时使用新名称，并在history/analyze/audit/finalize中保持一致。`finalize.py --atlas 新核心名 --toolret 新辅助名 --bm25-run-name 新独立BM25名`；独立BM25通过`bm25_preflight.py --config configs/full.json --run-name 新独立BM25名`运行。已完成模型推理的原始排名不修改；分析派生物可以重新生成，输入长度补充的原始版本也保留。

独立环境使用 PyTorch 2.6.0 / CUDA 12.4 wheel。配置中的 `device` 可以明确改为 `cpu`，须以新 run 名称执行；没有静默设备降级。BGE-small 的 model revision 从公开 API 元数据锁定，下载使用该 SHA，模型在项目内缓存，`trust_remote_code=False`、仅加载 safetensors。离线运行实验所需文件全部下载到项目内。所有直接和传递依赖见 `requirements.lock.txt`，实际环境另存 `data/metadata/environment.json` 及各 run manifest。

当前实现只支持BGE-small；不同`model`或超过512的`max_length`会明确报错，不会换成另一个模型继续运行。BM25的k1/b/epsilon、RRF常数、历史上限、批量大小、候选规模、查询数、种子和bootstrap次数在configs中配置。完整运行使用k1=1.5、b=.75、epsilon=.25；最终配置将这些原本的固定默认值显式列出，数值没有变化。

## 数据与版本

- [MCP-Atlas](https://huggingface.co/datasets/ScaleAI/MCP-Atlas)：`train` split，500 行，5 个原始字符串字段。轨迹解析为 OpenAI 风格 message 列表。
- [官方仓库](https://github.com/scaleapi/mcp-atlas)链接的 [gist](https://gist.github.com/geobio/d0272d41ea395376233f1617a3988860) 当前只含名称列表。完整 schema 从作者历史 revision `259f677da2a46a3c8abbb50bed6fc28c96340ec4` 恢复；没有编写缺失描述。
- [ToolRet 查询](https://huggingface.co/datasets/mangopy/ToolRet-Queries)有 35 个配置，split 是 `queries`；[工具](https://huggingface.co/datasets/mangopy/ToolRet-Tools)有 `code/customized/web` 配置，split 是 `tools`。保留所有原始 labels，native `query` 是路由输入，native `instruction` 保留用于审查、未混入路由输入。
- 原始下载清单 `data/raw/downloads.jsonl` 记录公开 URL、时间和 SHA256。网络错误日志 `download_errors.jsonl` 只记录公开下载错误。项目工作区没有 `.git`，因此项目 commit 为 null，并记录全部研究源码哈希；上游 repo commit 和 HF/gist revision 单独记录，不能冒充本项目 commit。

## 解析与泄漏边界

`data/processed/atlas_tasks.json` 保留每个已完成批次的名称、参数（含原字符串）、返回、源 message index、assistant 自然语言。`atlas_samples.json` 保存 step 索引、目标集合、候选集、分组；历史通过 `tasks[task_id].batches[:step_id]` 精确引用，避免重复存储长轨迹。下一批次的参数、返回和所有 assistant 自然语言均不进入路由输入，GTFA_CLAIMS 未被预处理输出或检索器使用。

同一 assistant 消息中的调用作为一个批次，按 call ID 匹配全部结果后才能成为下一样本的历史。多目标使用集合；Repeat 是目标集合包含于最近批次，Switch 是两者不相交，部分重叠单列 mixed。revisit 与 unseen 是可重叠诊断标签；server_switch 使用服务器集合不相交。schema 名称完整匹配的任务才进入 full view；name view 不补造描述。目标不在原始候选集的任务整体排除并保存原因。

## 检索和输入

BM25 使用 rank-bm25 0.2.2、k1=1.5、b=.75、epsilon=.25；分词为小写英数并拆分 CamelCase 和下划线。BGE 遵循[官方模型卡](https://huggingface.co/BAAI/bge-small-en-v1.5)：query 加 `Represent this sentence for searching relevant passages: `，文档不加；CLS pooling、L2 normalization，float32。Dense cache key 包括模型 SHA、pooling、normalization、max_length 和原始文本。Hybrid 是两种排名的 RRF（k=60）；separate_rrf 是任务/历史各自检索后等权 RRF，再进行 hybrid RRF，不能解释为线性分数融合。

H0 原任务；H1 最近批次名称；H2 最近批次名称/参数；H3 最近批次交互；H4 全部历史名称；H5 全部历史交互；H6 最近两批次交互。no_names 仅移除显式工具名称字段，arguments/observations 中的名称文本不替换；dedup_names 仅保留每个名称的第一次显式出现，其他内容保持。它们是诊断消融。所有历史在输入前截断至 token budget，优先完整保留用户任务，剩余空间保留最新历史后缀。H0 与各条件共享用户文本；若用户自身超出 budget，明确记录 `user_truncated`。原始字符/token 长度、实际保留量、截断标志和最终文本写入 `input_audit.jsonl`。因此 H5 意为完整历史来源，**并不声称所有历史都完整进入 512 token 的模型**。

主 history cap=384；128/1024 的敏感性运行仅对 H0/H3/H5，所有条件共享 512 token 总输入限制，因此 1024 不等于实际使用 1024 历史 token。它用于检查总预算下的饱和，不是长上下文模型实验。

## 指标与推断

Recall@K = Top-K 覆盖的参考标签比例；Hit@K = 至少一个标签在 Top-K；MRR 使用首个参考工具；nDCG 使用原始标签 relevance（Atlas 为1）。reference next tool 是可行路径，不是唯一正确工具。排名变化与惯性事件均为检索层诊断，不表示 Agent 实际执行错误或安全越权。

gain = H0 未命中而历史命中；harm 反之。报告全部样本分母与相应 baseline miss/hit 的条件分母。Previous Tool Rank 对多上一工具取最佳名次；promotion = baseline rank - history rank；reference demotion = history rank - baseline rank。惯性事件要求 Switch、上一工具提升、参考新工具下降同时成立；并另报退出 Top-K、上一工具从不领先到领先参考工具。所有排名并列按固定工具 ID 排序。

task_id 哈希固定 20% dev / 80% test；一个任务的所有步骤保持一起。配对 bootstrap 以任务为抽样单位、每次对抽到任务的全部样本求差值均值，95% percentile CI，seed=0，2000 次。它是 step-weighted estimand，长任务贡献更多步骤；不将步骤当作独立抽样单位。H0/H1/H3/H5 为核心比较，其余探索性比较存在多重比较风险。检索不训练、不随机生成，不能把同一确定性输入重复三遍视为独立模型重复。

ToolRet 规模实验使用固定 full-corpus BM25 IDF，以免候选规模改变时 IDF 同时变化；每个规模内重算 RRF。500 个查询均匀按 seed/hash 选取，三个采样种子 0/1/2，随机候选嵌套。目标/查询相似候选基于 BGE，属于未标注工具，不称作负样本，且 query-similar 对 BGE 有选择耦合；相似候选本身是确定性的，三个 seed 不提供独立证据。Full corpus 各组相同，只评价一次。原始索引/得分/完整排名保存在逐查询 NPZ，索引由 `tool_index.json` 解码，CSV 的 raw_key 提供定位。

## 限制

本研究不复现 ACE-Router、不训练 history-aware router、不进行在线 Agent rollout。参考轨迹、静态全任务 query、旧 schema 对齐、信息视角、检索词汇偏好和截断都可能造成效应，不能从这些离线结果声称 LLM Agent 的因果惯性、ACL readiness 或有效防御。
