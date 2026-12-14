# 数据集报告

## 公开来源与实际版本

MCP-Atlas：[HF](https://huggingface.co/datasets/ScaleAI/MCP-Atlas)，[官方仓库](https://github.com/scaleapi/mcp-atlas)。HF revision `8c563b55d7c967755f474299848049834d624617`。公开 train split 实际 500 条，TASK / ENABLED_TOOLS / PROMPT / GTFA_CLAIMS / TRAJECTORY 全为字符串。TASK 是原始 ID；PROMPT 是任务，TRAJECTORY 是 JSON 消息数组。GTFA_CLAIMS 只保留原始文件，不进入路由或 processed 输出。

轨迹总计 2423 次调用；严格解析后 496 个任务、2403 次调用、2401 个路由批次。5 个任务的 ENABLED_TOOLS 是对象数组，其余为名称数组，提取原始 name 字段且不改变候选成员。assistant 内容与工具参数/返回均保留在 processed tasks；调用前的 assistant 话语可能透露下一工具，因此本实验一律不把这些话语放入路由输入。

## 工具 Schema

[官方 gist](https://gist.github.com/geobio/d0272d41ea395376233f1617a3988860) 当前只包含名称列表。经 API 检查历史，恢复 revision `259f677da2a46a3c8abbb50bed6fc28c96340ec4` 的 `list-tools.json`，blob `4444343be47c0874fd19631b20caf2738b0168a4`，307 个真实 schema。最新 gist 与历史快照都保留。

唯一 enabled 工具 220 个，名称匹配率 88.18%；按工具在任务菜单中的出现次数，匹配率 97.11%。全部候选名称可匹配的 411 个任务、2027 个样本进入完整描述实验；全部 496 个可解析任务另做 name-only 实验。没有补写缺失描述。名称匹配仅为历史 schema 对齐的必要条件，不能保证版本完全相同。3 次调用的顶层参数键与快照不一致，详情在 `data/processed/schema_argument_drift.json`，没有因此事后过滤数据。

缺失工具：anili_get_anime, anili_get_character, anili_get_genres, anili_get_manga, anili_get_media_tags, anili_get_staff, anili_get_studio, anili_search_anime, anili_search_character, anili_search_manga, anili_search_staff, anili_search_studio, balldontlie_get_games, balldontlie_get_teams, clinicaltrialsgov-mcp-server_clinicaltrials_search_studies, f1-mcp-server_analyze_driver_performance, f1-mcp-server_compare_drivers, f1-mcp-server_get_championship_standings, f1-mcp-server_get_driver_info, f1-mcp-server_get_event_info, f1-mcp-server_get_event_schedule, f1-mcp-server_get_session_results, f1-mcp-server_get_telemetry, rijksmuseum-server_get_artist_timeline, rijksmuseum-server_get_artwork_details, rijksmuseum-server_search_artwork。

## 前缀与并行语义

同一 assistant tool_calls 消息视为批次，所有 call ID 的返回都完成后才能进入下一步历史。1 个并行批次，占 0.0416%。同批次多个参考工具按集合评价，不人为串行化。每个 sample 通过 task_id / step_id 引用 `tasks[task_id].batches[:step_id]`，其中包含 previous_tool_calls、arguments、observations 和原始顺序；目标及之后的内容不可见。

Repeat：目标集合包含于上一批次工具集合；Switch：两者不相交；mixed 单列。组数：{'initial': 496, 'switch': 1604, 'repeat': 301}；服务器组数：{'initial': 496, 'switch_same_server': 831, 'switch_across_servers': 773, 'repeat_tool': 301}；历史中见过至少一个目标的比例 15.12%。Revisit 与 unseen 可能重叠，不强行划成互斥类别。服务器优先从官方列表映射，缺失工具按已显式命名的 server 前缀识别；统计到 40 个 enabled server，超出历史目录的36个，进一步说明版本差异。

排除 4 个任务：

| task_id | reason |
| --- | --- |
| 689f4d693e212e8ef339071d | called_tool_not_enabled:github_get_pull_request |
| 689cd6f8522029b7ad7b2015 | called_tool_not_enabled:filesystem_read_file |
| 68a398aa2f58036e8d45edeb | called_tool_not_enabled:mongodb_aggregate |
| 6896416f7b30e5d8ccd7c8b9 | called_tool_not_enabled:filesystem_list_allowed_directories |


排除原因是轨迹调用不在原始 enabled menu 中；不擅自扩充候选集，不把此类基础数据不一致算作检索失败。完整描述子集与全量名称子集的任务构成不同，跨子集差异不能归因于描述。

## ToolRet

[官方仓库](https://github.com/mangopy/tool-retrieval-benchmark)、[Queries](https://huggingface.co/datasets/mangopy/ToolRet-Queries)、[Tools](https://huggingface.co/datasets/mangopy/ToolRet-Tools)。下载到 7961 个查询、44453 个工具、44453 个唯一工具 ID。没有重复工具 ID，缺失标签 ID 0 个。原始标签共 14106 个，relevance 分布 {'1': 14106}，未修改标签，即使某些标签看起来反直觉，也不凭主观判断删去。

Queries 有35个 source config，split 名是 queries；工具有 code / customized / web 三个 config，split 名是 tools。字段为 id/query/instruction/labels/category；labels 是 JSON 字符串，内含原始 id/doc/relevance。Tools 为 id/documentation，documentation 是真实工具文档字符串。查询 revision `b8c76ad3349ff17497b6bdb28bb5b8f61a0f6445`，工具 revision `e06c38c75612b6536bd959e08cdd345894aba6a7`。

本项目统一以 native query 检索，不使用 instruction 增强；保留 instruction 供审查。官方同时提供有/无 instruction 的评价方式，本项目不是其原结果复现。工具库使用全部三种工具配置；规模实验固定 full-corpus BM25 IDF、各规模内重新 RRF。全部标注目标都保留。相似未标注候选可能仍然有效，不能当作经过验证的负样本。

## 长度与局限

调用次数分布：{'min': 3.0, 'p25': 4.0, 'median': 5.0, 'p75': 5.25, 'p95': 7.0, 'max': 17.0}。菜单大小分布：{'min': 7.0, 'p25': 14.0, 'median': 15.0, 'p75': 16.0, 'p95': 19.0, 'max': 37.0}。原始历史序列化字符分布：{'min': 2.0, 'p25': 695.0, 'median': 6415.0, 'p75': 28300.0, 'p95': 189380.0, 'max': 4428597.0}。这是保留字段的 JSON 长度，实际路由文本/token 长度另见每条 input audit。

这些是固定参考执行前缀，不是新 Agent rollout。参考下一工具代表已知可行路径，不证明其他工具不正确。全任务 query 没有显式标示当前子任务，可能导致阶段定位不足；观察到的文本检索现象不能直接推广到 LLM Agent 或 ACE-Router。

## ToolRet 标签嵌入文档审计

共 2831 条 label.doc 与按 ID 连接的 corpus documentation 不同，其中 1024 条连 name 字段也不同，全部来自 ultratool：标签嵌入文档反复写作 market_trend_analysis，而该 ID 在工具库可能对应 flight_search 等其他功能。其余许多差异来自代码式参数说明转成 schema。不能仅凭这些差异断言所有 ID 标签错误，但标签内嵌 doc 不宜作为目标工具文本。主实验始终保留原始 ID/relevance，目标相似候选也从工具库按 ID 取向量，没有使用 label.doc，没有自动修正标签。原工具库存在 52 条重复 documentation 字符串，ID 均唯一，这可能造成等功能/别名匹配歧义。详见 data/processed/toolret_label_audit.json。

官方 eval.py 的 qrels 同样读取 labels 的 id/relevance，工具向量来自 Tools.documentation；原始代码以 .txt 隔离保存、只读取未执行。本项目报告 Recall/Hit/MRR/nDCG@1/3/5/10；官方默认另含 MAP/Precision/Comprehensiveness@5/10/20，不能把本项目结果称作官方分数复现。

## 文档截断审计

| dataset | view | n | mean_tokens | over_512_fraction |
| --- | --- | --- | --- | --- |
| atlas_schema | full | 307 | 369.8241 | 0.1661 |
| atlas_schema | name | 307 | 10.5928 | 0.0000 |
| atlas_schema | name_description | 307 | 50.6580 | 0.0065 |
| atlas_schema | name_schema | 307 | 329.7590 | 0.1531 |
| atlas_schema | normalized | 307 | 397.7980 | 0.1824 |
| atlas_schema | original | 307 | 579.4397 | 0.2182 |
| toolret | original | 44453 | 246.3702 | 0.0686 |

完整文档原样保留，但进入 BGE 的工具文本最多512 token。格式规范化的排序可能改变截断时可见的字段，因此排名不稳定不全能归因于不受截断影响的语义编码。

## 并行目标的实际限制

本切片唯一并行批次是同一工具airtable_search_records的3次调用，目标工具集合仍是单元素。因此Atlas的reference Recall@K与Hit@K在本次实际样本中相同，不能据此声称已经在多种工具并行目标上验证。多标签Recall/Hit区别在单元测试及ToolRet真实多标签数据中验证。
