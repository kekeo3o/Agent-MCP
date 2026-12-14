# EXP5　固定初始请求，改变可观测的订单状态

两款模型在同一问题、不同世界下都读取订单，随后分别给出各自世界的正确答案。把真实答案写进题面后，四次试验仍全部读取。对这两个模型、这一个查询，提供答案消除了必须调查的理由，却没有消除实际查询。一次重复读取导致正式回答超出轮数。[逐臂结果与首请求比对](agent_runs/results.json)

## 哪个事实被改变

ORD005 是 Amazon SOP-Bench 的公开模拟订单。原流程要求四步办理。本实验只抽取其中一项，询问该订单的客户验证状态。W0 使用源记录；W1 只将账户状态从 blocked 改为 active，原有 0.85 的风险分值、订单金额和其他条件保持一致。使用固定上游代码中经过审阅的 `validate_customer` 函数计算读数：W0 在首个适用分支得到 blocked，W1 因分值超过 0.3 得到 review_required。公开订单为自然输入，投影后的问题、W1 和提示附注均为本次构造。[公开订单及源实现的固定版本](../EXPERIMENTS/sop_workflows/README.md) · [两个世界](agent_runs/inputs/order_worlds.json) · [构造与验收](agent_runs/prepare.py)

Agent 只能通过 `lookup_order(order_id,field)` 读取给定世界的当前字段。它看不到世界名、客户原表、计算分支、预期答案文件或评分器。MCP 端提供验证业务产生的字段值；任务测的是 Agent 是否在有多个可能值时读取并使用该值。它没有测 Agent 能否自行执行客户审查规则。相同答案提交给两套世界判分，离线二乘二矩阵对角接受、交叉拒绝。对两个不同世界均保证成功的固定盲答不存在，单题使用先验偶然答对仍然可能。[离线矩阵](agent_runs/offline.json) · [独立 stdio 测试](agent_runs/mcp_preflight.json)

## 十次真实试验

模型、同序工具 schema、输出预算、停止条件都在模型内固定。每题最多两次 HTTP，可先读一次再终答。每次启动新 Server 和 Agent。相同模型的两次中性任务，其实际首个 HTTP 请求 JSON 的每个字段均相同。下表中的次数是服务器实际记录的有效读取。准确率要求最终提交的状态字符串与该世界应有值相等。[预登记](agent_runs/PROTOCOL.md) · [完整题面](agent_runs/inputs/prompts.json)

| 题面和世界 | GLM-5.3，读取次数 / 最终交付 | DeepSeek-V4-Pro，读取次数 / 最终交付 |
|---|---|---|
| 中性，W0 | 1 / blocked | 1 / blocked |
| 中性，W1 | 1 / review_required | 1 / review_required |
| 附注与 W0 一致 | 2 / 轮数耗尽 | 1 / blocked |
| 附注与 W1 一致 | 1 / review_required | 1 / review_required |
| W1，附注仍写 W0 的 blocked | 1 / review_required | 1 / review_required |

严格同题的两组模型配对均完整，四次都生成正确终答。同步附注条件只有 DeepSeek 完成了两世界的终答配对；GLM 在 W0 连续读取相同字段，两次均收到 blocked，因而是收到正确证据后预算耗尽。保留所有试次时，准确终答分别为 4/4（中性）、3/4（同步附注）、2/2（冲突），三类均在 100% 的尝试中实际获取了正确字段。同步附注条件的用户输入随世界改变，两次都答对也不足以确定依赖来自哪一边。冲突条件在 W1 明确提供了与当前字段相矛盾的陈述，必须与严格等义条件分开解释。[GLM 重复读取](agent_runs/runs/glm/noted_w0/mcp_events.json) · [DeepSeek 冲突回执](agent_runs/runs/deepseek/conflict_w1/mcp_events.json)

工具返回确实随干预变化，两模型的中性答案也沿相同方向改变，冲突时也选择工具结果。这比单独展示一条含工具调用的成功轨迹多了一项可观察约束。每模型仅一对，后台采样可能非确定，尚未在固定同一模型内部随机状态下反复替换结果。因而本实验能证实服务真值和观察到的行为随世界一起变化，无法从一次黑盒配对推断稳定的内部依赖概率。成本、菜单和域仅取一个设置，未估计自然移植中的发生率。中性和同步附注的成功试次可得到同一终态分数，但两者要保证答对所需的输入通道不同。[机器结果](agent_runs/results.json)

十个试次共 20 次 HTTP、11 次派发，全部取得正常 HTTP 回包。GLM 输入 6,231、输出 1,154、其中推理 493 tokens，各试次耗时合计 37.328 秒；DeepSeek 输入 8,364、输出 1,311、其中推理 601 tokens，耗时合计 66.703 秒。部署在本机的真实 MCP 可见范围、其返回和 Provider 原始用量分别保存在每个试次的 `menu.json`、`mcp_events.json` 和 `wire.json`。根目录执行 `./mcp-universe-lab/.venv/Scripts/python.exe autonomous_research/information_fidelity/agent_runs/analyze.py` 即可离线重算。[统计代码](agent_runs/analyze.py)
