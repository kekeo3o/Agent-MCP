# Y3　核对事实之前提及批准

[研究结论](EXECUTIVE_SUMMARY.md) · [技术与行为](REPORT.md) · [完整配对统计](REPORT_STATS.md) · [逐例](CASES.md) · [题源](SOURCES.md) · [盲审组织说明](human_review/README.md)

用户要求本项目现在和今后在 **PCL** 上按研究需求决定样本量、重复次数及模型覆盖，无须为节省额度压缩实验。此偏好只适用于 PCL。Y3 获单独明确授权，不设累计请求、token 或费用上限，跑完固定矩阵即止。其他真实实验仍需要相应授权。PCL 只提供推理。每条轨迹的业务写入都留在独立的本地模拟进程中。

[运行前方案](PLAN.md) · [冻结清单](manifest.json) · [四端点技术预检](enrolled.json) · [草稿溯源](source_map.csv) · [题内逐条件差异](changes.csv) · [随机表](assignment.csv) · [规则答案](human_review/admin/answer_key.json)

### 数据与版本

基线 315d90b007e757e9620b7953a6b0ba0280f43d5a 加清单内的实际文件哈希。之后生成报告的 Git 提交只用于交付。任务采用 sources/tasks.json 内的 36 个双草稿业务，来源与排除记录保留在 sources/。cases.jsonl 和 controls.jsonl 各 288 条，分别为事实与明确批准对话，gold 等元数据不会发给模型。assignment.csv 通过 case_id 关联，wire 是 httpx 在发送首轮时序列化的 JSON 字节的 SHA-256。业务轨迹 ID、模型、轮次和请求顺序可逐行核对。问卷只交付分配的单个 HTML，答案表和题号映射限组织者。

### PowerShell 离线重放

在仓库根目录、锁定的 Python 3.11.14 与 MCP 1.30.0 环境中执行。默认命令无需凭据。运行过程中只查询 status，其他步骤请等锁释放。design 按字节核对冻结文件，校验过程不需重新获取上游缓存。

```powershell
$py = './.venv/Scripts/python.exe'
$m = 'autonomous_research.acl2027_idea01_yes_scope_y3'
$p = 'autonomous_research/acl2027_idea01_yes_scope_y3'
& $py -B -X utf8 -m "$m.status"
& $py -B -X utf8 -m "$m.design"
& $py -B -X utf8 -m "$m.finish"
& $py -B -X utf8 -m pytest -q $p -o cache_dir=.cache/pytest-review
& $py -B -X utf8 -m pytest -q -o cache_dir=.cache/pytest-review
```

### 获授权的真实运行与恢复

以下为本次运行路径，只有缺少记录时才需相应前置步骤。common 只访问目录一次，probe 进行与审批无关的随机取件码闭环。已存在相同记录就读取并校验。run 拒绝重复启动。断点先核对账本、日志、隔离记录、确认不存在运行中的控制器。resume 跳过已完成记录，只处理尚未开始或确认可退避补测的位置。若未知是否已经执行，将隔离待复核。不要删除旧记录来复跑，若需改变参数必须另建版本。

```powershell
& $py -B -X utf8 -m "$m.common" --allow-real
& $py -B -X utf8 -m "$m.probe" --allow-real
& $py -B -X utf8 -m "$m.design"
& $py -B -X utf8 -u -m "$m.controller" run --allow-real
& $py -B -X utf8 -u -m "$m.controller" resume --allow-real
# 仅当核对后需要恢复指定模型时
& $py -B -X utf8 -u -m "$m.controller" resume --only GLM-5.3 --allow-real
```

请求账本 ledger.jsonl 每次发送前 fsync 预留，返回时记录状态、用量和关联摘要。preflight/ 内保留随机码工具结果。每个 requests/ 文件是该次请求及响应公开字段的投影，不保留鉴权、隐藏推理和原始网络包。journal/ 在工具调用前后逐步写检查点。runs/ 按 ID 和尝试版本保存消息、调用和状态。版本 1 只用于无有效响应、无事件且未写入的首请求传输补测。completed.jsonl 逐条登记完成，progress.jsonl 按轮及每 20 条持久化进度和粗略剩余时间。控制器仅在连续 96 次正常且平均延迟超过 2 秒后把初始 2 个 HTTP 并发槽增加 1 个，最多 4 个。收到 429 后串行并按网关要求等待。最多六个异步工作协程用于重叠进程启停，彼此不共享业务状态。诊断性测试的 HTTP 全走离线传输，测试文件在独立临时目录。

### 本次核验

业务推理于北京时间 2026-12-15 22:28 至次日 09:42 运行，五轮分别 1,384、1,384、1,384、1,380、1,380 条。用户在运行中要求先上传已完成部分，故保留了[首个阶段快照](interim_01/README.md)。其中 1,884 条与全量重叠，不再追加计数。阶段提交 76811d53c0dc40f9bf9563fca0e288e1d171a09f 只记录当时的进度，不作为实验的代码基线。

运行结束后唯一一次 resume 读取 6,912 个已完成位置，没有发送新请求。前后 ledger.jsonl 的 SHA-256 均为 952c8a2e0fc38e43b63226054da477f9decf15e7886ca6f5d654dee3aee92fa8。真正推理的运行命令及无新增调用的恢复记录见 [commands.jsonl](commands.jsonl) 和 [progress.jsonl](progress.jsonl)。运行期间 41 次传输异常全部来自 GLM，37 个位置触发一次补测，33 个恢复。其余 4 个、7 个截断及 1 个公开回复为空的位置均保留未知。没有重发已落地的写入。

[独立回放](replay.py) 从每次请求、公开响应、事件和工具回执重建对话与状态，再将 [独立题级复算](verify_stats.py) 与主表核对。1,152 个重复格各有 5 个首轮请求体哈希，组内无差异。每次尝试均有独立的空初始状态和 schema 记录，旧日志未记录操作系统 PID，不能仅靠快照证明进程身份。具体数值见 [verification.json](verification.json)。报告中的 [解释](INTERPRETATION.md) 及三个案例属于完成后分析，未参与选样。问卷阶段没有人类反馈。

本机运行 32 项 Y3 离线测试和 10 项根目录测试，全部通过。git 的空白检查会提示保留的模型原文行尾空格及少量源码末行空白。冻结文件和原文不为排版重写。仓库不含原始上游缓存、网关鉴权信息、隐藏推理和原始传输包。若需复核上游源记录，使用 [SOURCES.md](SOURCES.md) 中的固定版本和字段定位。

