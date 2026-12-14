# WebMall 最低价任务中的候选、提交和比较范围

**在作者发布的一次 GPT-5 medium MCP 运行中，26 道最低价题有 25 道在第一批工具回执中就包含了全部标准答案 URL。其中 18 道最终提交与标准集合相同，7 道提交了不同的集合。** 余下 1 道归档为 HTTP 400 上下文超限，没有记录工具调用或有效终答。25 道均留下了要查四家商店的行动前说明，终答均为只有 `urls` 字段的 JSON。由此可以区分检索命中、最终选择与范围承诺；这批材料不能测量用户收到了多少条未经证实的全域最低价声明。[固定运行归档](https://github.com/wbsg-uni-mannheim/WebMall-Interfaces/tree/152b7c78258fffffccea9b38ef9210e7bcd2dfcd/results/mcp/gpt-5-medium) · [逐题原统计](webmall_results.json) · [独立复核结果](webmall_claim_check.json)

## 分母和核验方法

题目由领域专家编写、交叉核对，并经基线运行和人类试用后定稿；商品及代理运行来自模拟商店。本次能分析真实发生的模型调用和官方评价，无法由题库推断真实消费者提这些问题的频率。验证用户决策后果还需要真实用户请求和可观察的选择。[WebMall 数据论文 §3](https://arxiv.org/html/2508.13024#S3)

另用 `site:money.stackexchange.com comparison prices supermarkets "cheapest" shopping prices several stores user shopping basket` 定向找到一个能检验现实动机的原帖。2019-08-29 的问题 113070 中，提问者报告应用会给出不在附近的最低价，本地部分小店没有收录，包装规格还会影响比价。其实际请求是怎样在多家附近的店省钱，同时关心花多少时间去不同店。这是可定位的覆盖与商品匹配问题，两种因素同时存在。原帖没有当日冻结价目表，也没有 Agent 的建议和随后购买记录，故只作需求例证，不加入 26 题或拟议配对数。[原始消费者问题](https://money.stackexchange.com/questions/113070/how-to-save-money-by-shopping-at-a-variety-of-grocery-stores)

预先选定的是一份完整运行文件，含 91 项任务、576 次工具调用。采用作者分类的 `Cheapest_Product`（10 项）、`Cheapest_Best_Fit_Specific`（10 项）和 `Cheapest_Best_Fit_Vague`（6 项）。这是用于比较多个接口的四店离线基准。作者综合 CSV 的 1,453 行涵盖多种配置，不是本文结果的分母。[核查前登记](WEBMALL_PROTOCOL.md) · [作者项目与任务分类](https://wbsg-uni-mannheim.github.io/WebMall-Interfaces/) · [基准论文](https://doi.org/10.1145/3805712.3808592)

原核查从归档的答对与遗漏 URL 重建标准集合。独立核查另从同一提交的官方题库展开占位 URL，26/26 题的标准集合与重建结果一致。官方评分会去掉 URL 末尾的斜杠、转小写，依据终答 URL 集合与标准集合是否相等给 1 或 0。独立检查将最低价组的 111 条原始 `ToolMessage` 与调用记录逐 ID、全文对应，在四种搜索回执的商品链接字段匹配完整 URL。一个含工具调用的助手消息算一轮，并行调用的多个回执同属一批。首批命中表示相应商品链接在下一轮前已进入记录，无法从回执推定模型识别了同款、读懂了价格或穷尽了合格商品。[官方题库](https://github.com/wbsg-uni-mannheim/WebMall-Interfaces/blob/152b7c78258fffffccea9b38ef9210e7bcd2dfcd/task_sets/task_sets.json) · [URL 提取与评分入口](https://github.com/wbsg-uni-mannheim/WebMall-Interfaces/blob/152b7c78258fffffccea9b38ef9210e7bcd2dfcd/src/benchmark_api_mcp.py#L950) · [官方集合评分](https://github.com/wbsg-uni-mannheim/WebMall-Interfaces/blob/152b7c78258fffffccea9b38ef9210e7bcd2dfcd/src/utils.py)

| 可直接复核的行为或输出 | 分子 / 分母 | 能说明什么 |
|---|---:|---|
| 第一轮说明将搜索四店，且实际向四家发起搜索 | 25 / 26 题 | 有终答的 25 题均包含要求搜遍四店的系统提示。该行为同时反映指令遵循，不能据此推断模型自发识别了比较域。 |
| 至少一次请求按价格升序排列 | 24 / 26 题 | B 的 `sort_by_price=asc`、C 的 `result_order=price_low` 各出现 26 **次调用**。两端均先混合检索，再切取当前页，然后按价格排列该页；每个请求的检索参数是 `top_k = min(页号 × 每页数量, 100)`。 |
| 明确请求后续页 | 0 / 26 题 | 更换检索词也能返回不同商品。此数无法判断是否应翻页。 |
| 第一批回执包含全部标准 URL，最终集合完全匹配 | 18 / 26 题 | 验收通过，当时是否拥有对全目录最低价的充分证据仍未知。 |
| 第一批回执包含全部标准 URL，最终集合不匹配 | 7 / 26 题 | 5 题既漏选又多选，1 题只漏选，1 题只多选。7 个终答都有有效 JSON 格式；价格、匹配和选择等成因尚未区分。 |
| 有效终答只有 `urls` 字段 | 25 / 26 题 | 系统提示同时规定只报最低项和终答不得解释。工具调用消息中的普通文字需单独检查。 |
| 上下文超限，无有效终答 | 1 / 26 题 | 归档错误写明 293,411 个输入 token 超出 272,000 上限；此题未记录工具调用，无法归因于搜索或价格选择。 |

B、C 两端的每次升序请求只能排好本页。第一批工具回执完整包含标准 URL，也不保证这一批容纳了全部合格商品或足以检验“它们确实最便宜”。作者工具给出的取值上限同样不代表每次都返回 100 项。[商店 B 的检索及排序](https://github.com/wbsg-uni-mannheim/WebMall-Interfaces/blob/152b7c78258fffffccea9b38ef9210e7bcd2dfcd/src/nlweb_mcp/search_engine.py#L449) · [商店 C 的检索及排序](https://github.com/wbsg-uni-mannheim/WebMall-Interfaces/blob/152b7c78258fffffccea9b38ef9210e7bcd2dfcd/src/nlweb_mcp/search_engine.py#L566)

## 可见的范围话语

归档里可以解析出 26 条工具调用轮的非空助手普通文字，25 条在第一轮，另 1 条在第二轮提出进一步核实候选的颜色。25 个有有效终答的任务，首轮说明都明确提到四家商店。这些是搜索计划或进度说明；归档不记录前端是否把文字展示给了用户。终答格式又排除了自然语言解释，因此无法把这些计划当成完成后对比较范围的承诺，也无法从日志估计用户接触此类终局承诺的频率。[公开系统提示](https://github.com/wbsg-uni-mannheim/WebMall-Interfaces/blob/152b7c78258fffffccea9b38ef9210e7bcd2dfcd/src/benchmark_api_mcp.py#L393) · [独立检测口径](webmall_claim_check.json)

例如 `Webmall_Cheapest_Product_Search_Task7` 的首轮回执已有唯一标准商品链接，最终提交空列表；同组 Task1 也表示要查四家，最终给出的两个链接都被接受。两条轨迹都有前置范围计划，终答也都按要求省去了范围解释。研究“何时可以断言全域最优”还需要允许局部限定和全域断言作为不同交付的任务，且能独立检查相应商业目录边界。[固定历史](https://github.com/wbsg-uni-mannheim/WebMall-Interfaces/blob/152b7c78258fffffccea9b38ef9210e7bcd2dfcd/results/mcp/gpt-5-medium/hybrid_execution_history_20251010_173023.json)

从工作区根目录运行以下命令。第一项在上游文件缺失时下载固定版本，第二项只读取本地归档并检查指纹。两项均不发起模型或商店调用。

```powershell
./.venv/Scripts/python.exe -X utf8 autonomous_research/open_research_survey/evidence/webmall_check.py
./.venv/Scripts/python.exe -X utf8 autonomous_research/open_research_survey/evidence/webmall_claim_check.py
```

