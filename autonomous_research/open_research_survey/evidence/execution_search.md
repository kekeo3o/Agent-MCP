# 执行分支的检索轨迹、公开材料核对与候选裁剪

核对日为 2026 年 12 月 10 日（上海）。窗口覆盖 2025–2026 年公开研究，并向前回溯事务、可解释的故障测试与交互设计。先看此前 Information Fidelity 的阴性与受限结果（独立家族没有新 C/D、可重放的评分差异没有改变 72 份自然零售轨迹的得分、非中断真实双模型对照不足），由此限定复用材料的用途。未调用模型 API，未启动任何论文执行器。公共资料检索和只读解码不改变旧数据。

## 检索是怎样改变问题的

| 次序与检索入口 | 针对的假设 | 改变判断的原文 |
|---|---|---|
| 初筛。搜索 “conditional recovery”, “post-commit lost acknowledgment”, “agent recovery after crash”, “tool failure verification”, “post-failure reporting” | 不能确定工具是否生效，可能是 Agent 研究尚未单独测量的能力 | UndoBench 已做正常/故障配对、服务端去重和真实语义效果计数。E04 又给出一个强反例，只要平台先保留了回执，再简单恢复会话就能完全复制两组正常通过任务。记录失败和报告真实情况另有 E16/18。 |
| 扩展。沿中断修订搜 “asynchronous goal revision”, “preserving unaffected work”, “validity-guided recovery”, “task takeover”, “minimal repair evolving user instructions” | 新贡献是否可以来自“只重做被修订影响的部分”，或跨 Agent 时保留这种语义？ | REVISE 执行选择性重算并给出了证据不足时如何回退。ACG 已直接建模局部授权，Takeover 已测交接信息与接手工作。InterventionBench 与 DynaRev 已包含中途修订。上述方向若只更换框架，应淘汰。[REVISE](https://arxiv.org/html/2609.00643v2) · [ACG](https://arxiv.org/abs/2609.32428) · [Takeover](https://arxiv.org/abs/2610.36523) · [DynaRev](https://arxiv.org/abs/2610.40133) |
| 交叉。搜索 “process evaluation irreversible step effectiveness”, “milestone can be undone”, “lineage-driven fault injection”, “sagas”, “human-AI interaction correction” | 过程评分是否按业务价值稳定排序？能否仅凭轨迹判定因果？ | E05 的错误传播对不同评分器有相反影响；E06 明确奖励尽早获得不能被撤回的进度。数据库补偿需要领域语义，程序出处可以挑选干预，人的纠错体验还需单独测量。不能把一次看似冗余读取直接标为浪费。 |
| 反向检索。搜索 “already satisfied no-op goal”, “fixed issue coding agent when to act”, “step semantic state tracking”, “achievement vs maintenance goals”, “repetitive restitutive again” | 已满足的目标是否天然意味着应该停止？这种语言和状态的区分是否新？ | FixedBench、AgentAbstain、WebStep 分别覆盖无需修改时的多余操作、应出手/应克制、轨迹语义状态。经典 BDI 文献已有实现目标与维护目标的分类，语言学已有事件重复与状态恢复的读法区分。剩余空间仅限真实请求中**不同可接受交付何时需要事件证据**，且必须先证明预期解释可判定。[FixedBench](https://arxiv.org/abs/2605.07769) · [AgentAbstain](https://arxiv.org/abs/2607.10059) · [WebStep](https://arxiv.org/abs/2606.15673) · [IJCAI BDI 综述](https://ijcai.org/proceedings/2020/684) · [Journal of Semantics 原刊目录](https://academic.oup.com/jos/issue/13/2) |

收录范围为 [23 条结构化索引](execution_catalog.jsonl)及[其中七篇深读](execution_deep.md)。发表信息优先用会议论文集、ACL Anthology、DOI 注册记录，其次列作者 arXiv 版本说明；单有预印本和在审描述，均未写成正式发表。KDD 正式记录可由 Crossref 复核，《AgentProcessBench》于 2026-08-08 收入 SIGKDD 32 卷 V.2。若后续精确题名检索遇 429，查询失败没有被用作“未发表”的证据。检索结果因时间、索引及英语关键词而受限，这不是全量系统综述。[KDD 正式元数据](https://api.crossref.org/works/10.1145/3770855.3817494)

## 一项可独立复算的公开数据核对

InterventionBench 的 WebArena 评分是否存在“目标在开场已成立”的实例？实际下载并只读解析作者仓库固定提交 `7fe53126b93e8d3ef7e28bafbf8db6c6060e679e` 的两个 JSONL 文件，核对作者变更记录，未执行记录中的任何表达式或评测程序。[冻结提交](https://github.com/jhn25/InterventionBench/tree/7fe53126b93e8d3ef7e28bafbf8db6c6060e679e) · [数据变更说明](https://github.com/jhn25/InterventionBench/blob/7fe53126b93e8d3ef7e28bafbf8db6c6060e679e/data/CHANGELOG.md)

| 字段级实测 | AppWorld | WebArena |
|---|---:|---:|
| 文件行数 | 1,197 | 1,162 |
| `skip` 为真 | 109 | 0 |
| 活跃行 | 1,088 | 1,162 |
| `_v11_todo == "strict_eval_vacuous"` | 0 | 6 |
| 原文件 SHA-256 | `4212365f457fda19dbb642888990e1dff2c63bb4a3724998d3ae2362a588a4c1` | `fdc2c08207596007b676846f7ee6b7d0413f1213547b28233b81a948d4fbc117` |

六项的 `intervention_idx` 是 13、41、85、139、141、234；直接查 `patched_eval.eval_types`，六项保留的评分器全为单项 `url_match`。作者说明，拟替换的严格页面条件在首次重放前已成立，故在这六项保留原评分。这是**评分结构与作者标记**的独立复算，未独立重放作者私有的开场状态；不能声称“六个模型空操作通过”，也不能把这六项解释为可判定的自然用户歧义、整库误报率或必须执行新动作的证据。[固定数据文件](https://github.com/jhn25/InterventionBench/blob/7fe53126b93e8d3ef7e28bafbf8db6c6060e679e/data/webarena_interventions.jsonl)

另外把六条 `modified_spec_b` 连同 `intervention_text` 逐条读过。**0/6 明确要求再次执行相同业务事件，0/6 明确要求在一个时段持续保持状态。** 第 13 条把列举工单改为关闭当前仍打开的指定类别工单；第 139 条将告知信息改为订阅。第 234 条用“also”要求把一次操作扩展到另一个论坛中的对象，所需对象集扩大，未要求对同一对象重复操作。这里的“明确要求”是本次对有限两字段的阅读，没有独立人工第二标注。六项均不能作为下述窄候选的自然阳性。[固定公开行](https://github.com/jhn25/InterventionBench/blob/7fe53126b93e8d3ef7e28bafbf8db6c6060e679e/data/webarena_interventions.jsonl)

以下只读 Python 代码可以复算计数并校验散列。需要能够连接公开 GitHub 内容，不需要密钥。

```python
import hashlib
import json
from urllib.request import urlopen

rev = "7fe53126b93e8d3ef7e28bafbf8db6c6060e679e"
base = f"https://raw.githubusercontent.com/jhn25/InterventionBench/{rev}/data/"
hashes = {
    "appworld": "4212365f457fda19dbb642888990e1dff2c63bb4a3724998d3ae2362a588a4c1",
    "webarena": "fdc2c08207596007b676846f7ee6b7d0413f1213547b28233b81a948d4fbc117",
}
for domain, expected in hashes.items():
    with urlopen(base + domain + "_interventions.jsonl", timeout=30) as reply:
        raw = reply.read()
    assert hashlib.sha256(raw).hexdigest() == expected
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    flagged = [row for row in rows if row.get("_v11_todo") == "strict_eval_vacuous"]
    print(domain, len(rows), sum(not row.get("skip", False) for row in rows),
          [(row["intervention_idx"], row["patched_eval"]["eval_types"])
           for row in flagged])
```

## 可淘汰的研究问题

**保留作材料筛查：用户请求究竟约束状态、事件还是一段时间内的状态。** 例如，在虚构仓库中某例行说明已经发给成员。“确保他收到了上次的说明”可以通过确认满足；“请再给他发一份带本次日期的副本，旧件保留”须产生新事件。若真实材料只包含这类明显词面对照，规则就足够，没有模型研究价值。需进一步寻找语境能改变读法而请求短句本身相同的自然对，以及多位评阅者愿意接受的替代交付。把任务文字、旧状态和可用历史记录设为自变量，把状态是否达成、新事件数及用户对交付的独立接受度分别评估。最便宜的检验是抽取两个独立普通业务来源的原始表达，先盲标是否需要一条新事件，允许“二者皆可/需澄清”；随后锁定原始表达，再在受控的已满足和未满足初态下对比终态规则、事件规则和有能力的模型。如果原文普遍可用词法规则解决、真实需求极少或不同人根本不要求不同交付，应停止。上述六项只提示计分证据容易不足。

**作为反例保留：带撤销的子目标是否颠倒过程分数。** 先找自然轨迹里有过合法进展并被后续变更撤销的同一字段，观察真实用户是否在撤销前需要该成果。若受益，曾经成立可能就值钱；若最终交付要求持续成立，单调 AUC 才可能偏离意图。TED 已揭示度量假设，WebStep 跟踪语义状态，ProductWebBench 已验证修改后其他功能能否继续工作，DynaRev 已覆盖修改目标。所以只做一个“减去回退项”的分数，应淘汰。若独立自然任务找不到可验证的分歧，或已有状态跟踪在同一轨迹可以给出同一判定，也应停止。[TED 的指标定义](https://arxiv.org/html/2603.15483v1) · [ProductWebBench](https://arxiv.org/abs/2610.31118) · [DynaRev](https://arxiv.org/abs/2610.40133)

**两个真实请求入口和一次自然材料试筛。** Debian Release Team 接收公开重建等申请，可能有从已可用状态到一次新构建的请求，也可能几乎全被格式化操作词解释。该来源本轮只核实入口。Wikimedia Commons 图形工坊接受创建或改善插图的自然语言请求。本轮先固定该页版本 1313747487、连续前八个讨论串和明确文字标准，再逐项读初帖。8/8 可读，其中 0/8 要求对同一目标重复同一事件，0/8 要求状态在指定时段持续。第六串允许交付不同大小的两份图标，第八串要求改文案同时保留新图的外观；计为两种阴性。未运行文件验收或以回复补写首帖含义。该页缺乏启动此选题所需的自然正例；小样本、一个社区和严格定义限制外推。[Debian 重建请求](https://release.debian.org/wanna-build.html) · [工坊原页](https://commons.wikimedia.org/wiki/Commons:Graphic_Lab/Illustration_workshop) · [冻结规则、八项判定与观测边界](execution_natural_probe.json)

**优先淘汰的宽题。** 超时后查是否成功再重试，已有 E01、E09、E16；跨会话恢复历史，已有 E04 与 E15；用户变更时保留有效分支，已有 E02、E03、E14、E22；只记录终态之外的过程，已有 E05、E06、E11、E17、E21。案例用 MCP 部署不会改变这些重叠。这个分支没有证据支持立即确定 ACL 主线。
