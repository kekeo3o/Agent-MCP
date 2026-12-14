# 配对实验重算

同一组真实记录可重复离线评分。以下命令从 Agent-MCP 根目录运行，使用已部署 MCP-Universe 的独立环境。

```powershell
./mcp-universe-lab/.venv/Scripts/python.exe autonomous_research/information_fidelity/agent_runs/analyze.py
```

每个模型、每个条件的目录包含请求配置和题面、发给模型的全量工具 schema、每次请求与 Provider 回包、实际派发的 MCP 调用和回执、官方框架 trace、耗时和终态评分。ThreeStudio 另存最终 requirements.txt。HTTP 发送前记入 `runs/ledger`，无响应的请求也保留。保存 JSON 请求/响应正文不含 Header。网关返回的推理 token 已包含在 completion token 内。不要把上游因错误生成的兜底文字计为正常终答。

验证世界生成、确定性对照和真正的 stdio 端口可执行以下命令。依赖两个已有发布资源。固定的 ThreeStudio 档案在 `mcp-universe-lab/cache/threestudio.zip`。四份 Amazon 公开文件可按[上一阶段审计的恢复命令](../../EXPERIMENTS/sop_workflows/README.md)获取；也可以设置 `SOP_PUBLIC_CHECKOUT` 指向固定提交。程序先验 SHA-256。根目录还需保留固定的 MCP-Universe 源树和 MCPMark 子模块，具体提交见[环境报告](../../../mcp-universe-lab/DEPLOYMENT_REPORT.md)。

```powershell
./mcp-universe-lab/.venv/Scripts/python.exe autonomous_research/information_fidelity/agent_runs/prepare.py
./mcp-universe-lab/.venv/Scripts/python.exe autonomous_research/information_fidelity/agent_runs/preflight.py
```

实际模型运行入口包含 `--allow-real`、`--model glm|deepseek` 和 `--stage control|worlds|natural`。运行器复用已有完整试次，遇到未完成目录停下保留现场。一次只启动同一模型、同一条件的一个进程。公开源码的静态 Python import 提取只读取抽象语法树，工具不会执行项目代码或安装模型写入的依赖。每次文件变化只发生在新建的临时目录。复算和实际运行的处理位置见[实验协议](PROTOCOL.md)和[评分器](analyze.py)。
