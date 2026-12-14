# 调研状态与恢复入口

**截至北京时间 2026-12-10，本轮文献筛选、正文阅读、候选反驳和公开材料核查已完成。** 下阶段唯一优先项是验证自然比较请求是否存在可独立核验的“同候选、不同覆盖、不同合理决定”。书目领域已找到两条原问，购物也有消费者关于遗漏小店的原帖；可配对的冻结目录、用户选择和两名审阅者的独立判断尚待取得。[整合报告](FULL_RESEARCH_REPORT.md) · [阶段建议](RESEARCH_RECOMMENDATION.md)

| 工作 | 已完成及其边界 | 恢复入口 |
|---|---|---|
| 既有研究复盘 | 旧绑定配对、额外核查和轨迹材料仅作先验；独立适配家族的 NO-GO 继续保留。此前模型调用及其费用属于旧阶段 | [上一轮探索](../RESEARCH_RECOMMENDATION.md) · [独立验证](../information_fidelity/EXECUTIVE_SUMMARY.md) |
| 搜索与版本 | 工具 23、交互 23、执行 23、范围与近期竞争 29、跨学科 11 条，共 109 条；跨组重合 5 篇。104 篇有标题、代表作者、年份、状态、原文和纳入理由。补查线索另列。D 组保留 arXiv 元信息和正文 HTML 指纹 | [结构化书目](PAPER_CATALOG.md) · [机器可读记录](evidence/corpus.json) · [正文版本、章节及散列](evidence/scope_reading_sources.json) |
| 正文评读 | 工具、交互、执行和范围四组各 7 篇，共 28 篇。五组书目中的每篇阅读层次在索引单列。补查中的工程提案用于限定创新主张，未作为论文或实证样本 | [精读](PAPER_DEEP_DIVES.md) · [工具](evidence/tools_search.md) · [交互](evidence/interaction_search.md) · [执行](evidence/execution_search.md) · [范围与后续查新](evidence/scope_search.md) |
| 三种材料核查 | WebMall 单模型归档 91 个任务、576 次工具调用，最低价组 26 个；In-N-Out 的 AppWorld 公开文件 492 行；InterventionBench 的 6 个候选与 Wikimedia 的 8 个真实请求分别编码。后两种材料没有提供新方向需要的条件翻转、重复或维持证据 | [购物轨迹](evidence/WEBMALL_FINDINGS.md) · [替代路径](evidence/substitution_feasibility.md) · [干预数据](evidence/execution_search.md) · [原始请求定位](evidence/execution_natural_probe.json) · [独立书目需求检查](evidence/second_domain_probe.md) |
| 筛选和交付 | 13 个问题经二轮查新，3 个保留。对每项指定最近先例、反证、预算与退出条件。12 份中文 Markdown 均在本目录 | [知识地图](RESEARCH_LANDSCAPE.md) · [跨论文综合](CROSS_PAPER_SYNTHESIS.md) · [候选池](IDEA_POOL.md) · [三个方案](TOP_RESEARCH_IDEAS.md) · [竞争工作](NOVELTY_CHECK.md) · [撤回项](REJECTED_IDEAS.md) |

## 离线复算与重建

从工作区根目录在 PowerShell 运行下列命令。WebMall 输入在本目录的 `evidence/webmall/`。首个脚本核 Git blob 和 SHA-256，若本地缺固定输入会从作者仓库补取；第二个只读归档，按调用 ID、完整回执和结构化商品 URL 独立核查。均不需要 API Key、商店账户或 GPU。

```powershell
./.venv/Scripts/python.exe -X utf8 autonomous_research/open_research_survey/evidence/webmall_check.py
./.venv/Scripts/python.exe -X utf8 autonomous_research/open_research_survey/evidence/webmall_claim_check.py
./.venv/Scripts/python.exe -X utf8 autonomous_research/open_research_survey/evidence/assemble.py
```

如需用缓存重新提取 D 组版本和章节，先用已有、含 Beautiful Soup 的项目环境执行下面的命令，再执行上面的 `assemble.py`。其他分支的源文件为同目录的 `*_catalog.jsonl`、`*_deep.md` 和检索记录。In-N-Out 的文件定位、SHA-256 和可复制的离线统计代码在其核查文中。Wikimedia 历史直链当次未返回页面，记录保存了实际读到的公开页脚版本及连续选样顺序。

```powershell
./mcp-universe-lab/.venv/Scripts/python.exe -X utf8 autonomous_research/open_research_survey/evidence/collect_primary.py
```

**资源与验证。** 本轮模型推理 HTTP 请求 0，未运行付费模型、训练或 GPU 工作负载。下载论文和公开仓库发生了普通网络请求。工作区规定的 `./.venv/Scripts/python.exe -m pytest -q` 得到 10 passed；pytest 报告一条旧工作区缓存目录无法写入的警告。该测试验证既有软件，科研数字另以原始材料及上列复算检验。全部新增研究文件位于此独立目录。

恢复后最先看的材料是 7 个首批已含标准商品、最终仍不精确的任务，与同类别的精确任务做对照。只有明确自然请求、比较对象、冻结目录、范围可辨识且存在有意义的用户选择，才进入新模型实验；目前没有新实验排期或 ACL 主线承诺。[核查数据](evidence/webmall_results.json) · [阶段决策](RESEARCH_RECOMMENDATION.md)
