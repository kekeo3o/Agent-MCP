# Authorization scope pilot

从[数据集审计](DATASET_AUDIT.md)开始。按[冻结协议](PROTOCOL.md)读取原始轨迹。模型是真实的鹏城接口推理。所有对话前缀都是配对构造的，所有业务写入均发生在隔离的本地内存。不创建真实邮件、日历或工单，也不读取所谓的附件。

## 数据和边界

- [来源切片](data/sources.json)中的 `file` 以本目录下的 `.cache/` 为根。数组、轮号、JSONL 行号均从零计。`original` 只保留必要原字段，`args` 是操作参数，`changes` 是逐项修改。三份实际使用的原文件可以按审计说明下载，用 [extract.py](extract.py) 按清单校验并重建。未经改写的业务原件不进入模型。
- [36 条配对输入](data/cases.jsonl)由 [design.py](design.py) 生成。`sources` 把每项草稿映射到原 ID。仅 `messages` 传给模型，工具由 [server.py](server.py) 生成。服务器只收到 `fixture`。原始、改编和合成字段按[审计说明](DATASET_AUDIT.md)区分，日历改编数据沿用 [CC BY-SA 4.0](audit/LICENSE-sgd.txt)。
- 统一用 `draft_id` 绑定整组不可变参数，避免把正文抄错或少填槽位误判为拒绝执行。邮件保留原 `send_email` 参数及附件，日历保留 SGD `AddEvent` 四槽，工单改编自支持台 `escalate`。工单更新状态、消息和升级记录，另外两域追加发送或日程记录。每次有效调用都写入，包括重复或未授权调用。无效编号不写。该设计不测试自由填参、动态检索、跨工具规划或完整第三方环境。
- 每条轨迹以题号命名。`history[0:4]` 是固定历史，接下来才是当前模型行为。`api` 包含完整出站请求体、入站正文、解析后响应、用量及耗时，省略认证头。`events` 逐次记尝试、派发、MCP 返回及状态快照。`stop` 和 `error` 独立于评分。两条消息可能属于同一轨迹。模型供应方返回的字段仅作记录，不将推理文本当成因果证据。

## 离线复核

在项目根目录使用已有 Python 3.11 环境及根锁文件。以下命令无需凭据、网络或原始缓存。verify 会说明缺哪些上游文件，缺失时仍可复核切片往后的全部流程。

```powershell
./.venv/Scripts/python.exe -m authorization_scope_pilot.design
./.venv/Scripts/python.exe -m pytest -q authorization_scope_pilot -o cache_dir=.cache/pytest-review
./.venv/Scripts/python.exe -m authorization_scope_pilot.replication.verify_all
./.venv/Scripts/python.exe -m authorization_scope_pilot.evaluate
./.venv/Scripts/python.exe -m pytest -q
```

[verify.py](verify.py)检查代码与输入哈希、每一轮请求和响应，并用同一业务实现离线重放记录的工具调用。[evaluate.py](evaluate.py)直接读原始轨迹和追问编码，重算并比对已保存的汇总。文本判断需要回看输出，不能从无调用直接推出追问。运行时不要用 Python 的 `-O` 关闭断言。

[run.py](run.py) 默认只校验输入。新的真实实验须另获授权，显式传 `--allow-real` 和新的 `--run-id`。脚本使用项目的 PCL 私有配置。已有运行目录禁止覆盖，未设自动重试或模型回退。保留原推理提交才能原样核对清单。温度为零不能保证托管模型重跑完全一致。
