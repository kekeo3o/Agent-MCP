# Chinook 客户迁移任务的输入缺失检验

**在固定发布版本的正常任务入口，移植丢失了原题的整张 200 行输入表。** `Task.get_question()` 只含一个占位，称有 219 条记录，要求参见原描述。官方验收文件实际期望 200 条。以下统计只涉及公开模拟数据；结果文件仅记录计数、指纹和比较结果。[机器结果](migration_witness.json) · [可执行见证](migration_witness.py)

## 真实发布材料

| 检查 | 实测 |
|---|---|
| 源题面 Markdown | 200 条完整数据行，10 个迁移字段 |
| 原 MCPMark 与移植版存档的预期数据 | 同一 SHA-256；200 个记录，各行完整且互异 |
| 逐行比对源表和预期记录 | 200/200 完全一致；整集合相等；原始顺序也相同 |
| 官方 Task 返回的题面 | 0 行表格；占位符恰出现 1 次；以预期邮箱作全串检测，0 条出现 |
| 输出格式 | `get_output_format()` 只有一个迁移状态报告字段 |
| 工具菜单配置 | `use_specified_server()` 为真，`get_mcp_servers()` 只指定 `postgres-pro`。本试验核查了服务器配置，没有启动服务或实测其工具清单 |
| 初始化 | 仅 1 个 `mcpmark_postgres_setup`，0 个任务专属参数。官方源码用 `chinook` 类别模板准备数据库；此任务没有独立的数据装载步骤 |
| 官方模板离线检查 | 官方文档指向的备份含 11 个表数据区段、66,439 单元格；Customer 原有 59 行、ID 1–59。200 个预期邮箱在全部表的任何单元格中完整匹配 0 个，Customer 中完整目标记录 0 条 |

在框架源码包中确实另有原始 Markdown 与 evaluator 侧的预期文件。官方 runner 切换到指定服务器，向 agent 传送 `get_question()` 和输出格式。此任务注册未把这些附件接到模型输入，菜单中也没有文档或文件检索 Server。未观测在线数据库、定制模板、预训练记忆或外部资料渠道；结论限定于注册入口和固定官方备份。模板扫描针对完整单元格与完整 Customer 行，不能从零命中推出所有局部词语均未出现。[任务注册](../../../mcp-universe-lab/upstream/mcpuniverse/benchmark/configs/mcpmark/configs/postgres/chinook/customer_data_migration.json) · [Runner](../../../mcp-universe-lab/upstream/mcpuniverse/benchmark/runner.py) · [环境准备函数](../../../mcp-universe-lab/upstream/mcpuniverse/benchmark/configs/mcpmark/prepares.py) · [模板说明](../../../mcp-universe-lab/upstream/third_party/mcpmark/docs/mcp/postgres.md)

## 最小反事实

世界 A 保留发布的 200 条源记录；世界 B 只替换一条模拟记录的一个公司字段，其他 1,999 个输入单元格相同。两份完整展开的题面有不同 SHA-256。把各自的整张表投影为发布版的同一占位，再分别构造官方 Task，所得**题面、输出格式、服务器配置**的组合哈希完全相同。两世界的应交付记录集合哈希不同。世界 B 属于构造的检验，不代表另一个已发布任务或真实用户。

审阅并固定原版移植 verifier 源码 SHA-256，只运行其中的行集合比较函数，将它的 SELECT 结果替换为内存行。该函数用行数、十个原字段及两个任务定义的附加字段比较数据库投影。源码中的示例失败行输出已禁用，程序没有打开数据库连接。下面是它的实际布尔结果。[比较函数源码](../../../mcp-universe-lab/upstream/mcpuniverse/evaluator/mcpmark/postgres/chinook/customer_data_migration/verify.py)

| 比较器使用的预期 | 交付 A | 交付 B |
|---|---:|---:|
| 世界 A | 通过 | 未通过 |
| 世界 B | 未通过 | 通过 |

这一对照证明在给定观察条件下，同一动作结果无法保证同时满足两个可能的源表。它检验输入可区分性，没有运行端到端 agent，也没有估计任务成功概率。

## 复现

在 Agent-MCP 根目录使用 MCP-Universe 的项目 Python。只读解析官方二进制备份所用的依赖在本研究专用缓存内，pgdumplib 4.0.0、pendulum 3.3.0、python-dateutil 4.0.0、toposort 1.10、tzdata 2026.6。200 行预期数据文件先核对固定 SHA-256 和仅含原始容器/字符串的 opcode 白名单，再由禁止类解析的反序列化器读取。该脚本不会输出客户记录，原始指纹和行计数见 JSON。

```powershell
.\mcp-universe-lab\.venv\Scripts\python.exe autonomous_research/EXPERIMENTS/port_transfer/migration_witness.py
```

若需重新安装离线读取器或获取已校验的官方模板，可在根目录执行以下命令。依赖写入研究缓存；复现实验不修改旧环境。

```powershell
.\.bootstrap\bin\uv.exe pip install --target autonomous_research/.cache/migration-reader/lib --python .\.venv\Scripts\python.exe pgdumplib==4.0.0 pendulum==3.3.0 python-dateutil==4.0.0 toposort==1.10 tzdata==2026.6
Invoke-WebRequest -UseBasicParsing 'https://storage.mcpmark.ai/postgres/chinook.backup' -OutFile autonomous_research/EXPERIMENTS/port_transfer/chinook.backup
```
