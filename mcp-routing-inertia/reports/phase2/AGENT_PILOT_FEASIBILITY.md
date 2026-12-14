# Exp12 环境调查与未执行原因

只完成公开仓库只读调查，没有运行下游Agent任务，也没有报告TSR。

1. [ACE-Router官方仓库](https://github.com/euyis1019/ACE-Router)在commit53bc2213710880de83578081faf3b51193814f01已提供inference/evaluation代码；README仍声明模型权重与训练数据尚未提供。Qwen通用Router不是作者训练ACE-Router。其pyproject固定mcp1.13.1等，不能直接装入本项目要求mcp1.30.0的既有环境。
2. [MCPMark官方Filesystem指南](https://github.com/eval-sys/mcpmark/blob/cd45b7f57923b9b3985467f5139927575f83141c/docs/mcp/filesystem.md)确有无需个人账号的本地Filesystem任务，不应笼统归因为必须外部凭据。该版本公开完整验证器及独立测试根目录，原则上适合下一阶段。当前本机未在PATH发现node/npm/docker/git；wsl命令存在不代表Linux发行版或容器已可用。官方主要完整验证平台为macOS/Linux，Windows支持需逐项验证。
3. 本轮只有排名Router，尚未为公开任务验证器、固定环境快照、参数生成执行模型、隔离stdio工具根目录及四路由条件完成受控集成；现有父项目的虚构fixture不替代公开Benchmark。贸然把retrieval事件称Agent错误会跳过核心验证。因此条件“本地已具备真实MCP Agent执行条件”尚未满足，未强行搭建/调用真实个人服务。

本地前置命令探测结果：

```json
{
  "docker": null,
  "node": null,
  "npm": null,
  "git": null,
  "wsl": "C:\\Windows\\system32\\wsl.EXE"
}
```

后续实施：建立单独project-local agent虚拟环境，保持父项目MCP1.30.0不变；在工作区下安装所需本地Node运行时或使用经验证的Linux容器；固定上述MCPMark Verified commit并选10个公开easy filesystem任务，审计setup/verify脚本，确保所有路径落入专用test_root；逐任务恢复不可变模板并校验初始哈希。先完成一个真实MCP stdio任务的setup→execute→verify→reset，才扩至10任务×No/Full/Recent/State四条件。固定同一执行模型与参数上限，路由器只影响候选集。保留工具实参/结果/验证器输出；合法重复与替代路径需单独核查，不把它们自动判错。无需真实GitHub/Notion账号，也不使用付费API。

公开README、pyproject、tree和下载URL/SHA固定在data/metadata/phase2/agent_sources；下载代码作为不可信研究数据，没有执行。依赖不齐是当前状态，不是声明此Benchmark无法本地执行。
