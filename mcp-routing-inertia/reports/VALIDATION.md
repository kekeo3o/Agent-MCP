# 实际执行与验证

## 测试

| environment | returncode | command |
| --- | --- | --- |
| parent | 0 | ./.venv/Scripts/python.exe -m pytest -q -o cache_dir=./mcp-routing-inertia/.cache/pytest-parent --basetemp ./mcp-routing-inertia/.cache/pytest-tmp-parent |
| research | 0 | ./mcp-routing-inertia/.venv/Scripts/python.exe -m pytest -q -o cache_dir=./mcp-routing-inertia/.cache/pytest-research --basetemp ./mcp-routing-inertia/.cache/pytest-tmp-research |

上述历史命令已改为仓库根目录相对路径。原始 stdout/stderr 分别见 [pytest_parent.log](pytest_parent.log) 和 [pytest_research.log](pytest_research.log)；parent测试含真实synthetic stdio MCP集成和离线HTTP transport。研究测试包括并行前缀不可见、目标参数/返回突变不改变输入、身份消融只移除显式字段、多标签Recall/Hit区别、惯性方向、任务级bootstrap、真实数据前缀与任务split检查、长历史任务保留。

## 实际结果交叉核对

```json
{
  "full_bm25_crosscheck": {
    "rows": 18243,
    "ranking_mismatches": 0
  },
  "actual_model_truncation_rows": 0,
  "user_truncation_rows": 0,
  "unique_inputs_user_truncated": 0,
  "cases": 24,
  "logical_model_input_lengths": {
    "status": "completed",
    "logical_input_records": 132840,
    "actual_max_single_input_tokens": 512,
    "truncated_logical_records": 0,
    "instruction": "Represent this sentence for searching relevant passages: ",
    "note": "Concat uses one active query. Separate RRF uses query and nonempty history independently, each with the BGE instruction. Counts are logical inputs underlying cached vectors, not per-trial billed/API usage. Legacy concatenated length estimate is preserved as budgeted_concat_input_*; original results and saved input strings remain unchanged. All rankings, scores and retrieval metrics asserted identical."
  },
  "exp2_H0_crosscheck": {
    "rows": 6081,
    "ranking_mismatches": 0
  },
  "toolret_raw_ranking_metric_roundtrip": {
    "sampled_records": 24,
    "mismatches": 0,
    "seed": 0
  },
  "task_split_disjoint": true
}
```

拼接与双路编码的逻辑模型输入按保存的真实文本重新计数。双路编码的query/history各自加BGE instruction，分别记录token/字符列表、最大单路长度和总长度；缓存向量不被当作每次重新执行或计费usage。旧concat预算长度保留为budgeted_concat_input_*，原始长度版本的CSV/Parquet也保留。所有rankings/scores/目标和检索指标已断言不变。服务器缺失schema前缀回归审计确认当前样本0项变化。

## 运行与已解决问题

- 创建独立Python3.11环境；CUDA wheel公开下载较慢，最终安装成功，BGE全程本地RTX2060运行，无付费API。
- 首次模型API/gist历史资源下载有SSL EOF；重新读取同一公开资源成功，后来下载器加入4次有记录的网络重试，不是模型/菜单fallback。
- 官方gist最新版本缺失schema，检查历史恢复原作者快照；报告真实名称匹配与参数键差异。
- 初次从父目录收集子项目测试找不到包，增加子项目pytest.ini后通过；父目录旧pytest缓存有权限warning，最终验证缓存/临时目录显式放入项目。
- atlas_full初次全量运行中断以增加等价token缓存，部分记录保留，termination.json标记；正式完整运行是atlas_full_v2，没有把中断记录合并计入正式率。
- 原始长文本token计数会触发tokenizer超长提示；正式输入的actual_model_truncated另行核对，不能把计数提示当作实际送入模型超长。
- 所有超参数在configs中；dev/test按任务固定，随机候选seed0/1/2，完整原始排名、得分、模型版本、源码/数据哈希均保留。项目无.git，commit为null，未伪造commit。
- 运行中仅做缓存/安全文件名/报告导出等工程改进，run_config记录启动时源码哈希；最终源码哈希和processed文件哈希另外记录。输入/候选/评分规则没有在配对条件之间修改。独立全量BM25与Exp2 H0对照提供结果等价检查。

### 路径约束执行偏差

首轮父项目测试未重定向TEMP/TMP，其tempfile.TemporaryDirectory使用系统默认临时位置并自动清理；这轮未满足“所有写入限制在工作区内”的要求。首次绘图也未显式指定Matplotlib缓存目录，不能保证该轮第三方缓存全部在项目内。之后统一设置项目内TEMP/TMP、pytest basetemp及MPL/HF/TORCH缓存。没有主动操作工作区外已有的业务/实验室文件；未为了清理缓存再删除工作区外内容。依赖安装、模型和公开数据始终保存在项目内。

## 实际命令

```powershell
./.venv/Scripts/python.exe bootstrap_download.py
./.venv/Scripts/python.exe run.py profile
./.venv/Scripts/python.exe scripts/bm25_preflight.py
./.venv/Scripts/python.exe scripts/bm25_preflight.py --config configs/full.json --run-name bm25_full_crosscheck
./.venv/Scripts/python.exe run.py history --config configs/pilot.json --run-name atlas_pilot
./.venv/Scripts/python.exe run.py history --config configs/full.json --run-name atlas_full_v2
./.venv/Scripts/python.exe run.py analyze --config configs/full.json --run-name atlas_full_v2
./.venv/Scripts/python.exe run.py toolret --config configs/full.json --run-name toolret_full
./.venv/Scripts/python.exe scripts/audit_documents.py
./.venv/Scripts/python.exe scripts/validate.py
./.venv/Scripts/python.exe scripts/finalize.py
```

已存在run不会覆盖，复现须新--run-name。当前统计是探索性离线reference matching；不声称训练路由器、LLM决策、真实执行、安全越权或论文复现。
