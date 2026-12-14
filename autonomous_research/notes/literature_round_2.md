# 第二轮查新与修订

2026-12-10 上海时间 11:46。第二轮围绕“正确输出是否已获充分证据”和“输出相同的路径是否可互换”，向流程规范、QA、操作研究和 Agent 验证器扩展。具体查询包括 `agent policy sufficiently informed before mutating tool calls`、`support sufficiency disconnected reasoning HotpotQA`、`stochastic Boolean function evaluation test costs`、`Arazzo dependsOn output references`、`stateful tool evaluation milestone tool trace similarity`。

| 初步判断 | 新证据 | 研究决策 |
|---|---|---|
| 直接从最后成功推出 Agent 做过政策要求的核对，可能遗漏重要行为。 | Near-Miss 已定义这一问题，允许多个等效信息源，并对 50 个航空任务每模型四次模拟。PolicyGuide 已进一步处理跨轮流程。 | 放弃通用近失误检测的原创表述。独立变量改为当次语言是否改变检查义务，同时固定可观察事实。 |
| 让模型生成句柄再解析，可能天然改善绑定。 | NESTFUL 已发布变量引用格式；ToolSandbox 已有按前一快照提取值验下步调用的实现。OpenAPI/Arazzo 已能声明连接。 | 保留同类型同名来源竞争、替代来源和真实用户后果为进入下一阶段的条件。 |
| 能在不同初始输入上得到不同输出，即可证明原路径错误。 | SQL test suite 的前提是固定可重算程序。NESTFUL 数据卡样本中，一次性数值特化在原题正确、替换数字后不再成立。 | 把单任务成功、冻结程序跨世界等价、重新采样策略成功率分开。 |

代码审阅已复核三个 Git blob：SMCalFlow leaderboard 的 canonical round-trip 与 refer oracle，Spider 官方 comparator 的多库执行及排序语义，ToolSandbox 的条件快照比对、来源值抽取与里程碑图。未执行下载的外部代码。五份正式 PDF 与三个源码文件的摘要记录见 [来源清单](literature_sources.json)。详细来源与限制见 [综述](../LITERATURE_REVIEW.md) 和 [方法论](../RESEARCH_METHODOLOGY.md)。
