# Phase IV环境与资源

本文用 `$DGX_ROOT` 表示历史远程工作区根目录。该目录下的模型和运行环境未纳入仓库。

复用授权目录`$DGX_ROOT`，旧phase3只读，新文件位于phase4。SSH主机指纹与旧记录核验一致，不在源码、配置或报告保存密码。当前系统记录：`Linux-5.4.0-216-generic-x86_64-with-glibc2.35`。

DGX实际16张Tesla V100-SXM3-32GB，使用FP16，PyTorch2.6.0+cu124、Transformers4.51.3、Python3.11.14。Qwen3-8B官方revision b968826d9c46dd6066d109eabc6255188de91218；Mistral-7B-Instruct-v0.3 revision c170c708c41dac9275d15a8fff4eca08d52bab71。原生模板及强制Top10排序协议沿用PhaseIII，原权重只读。运行后对两个实际模型24个文件逐项重算完整SHA256，均与固定公开manifest一致，见model_integrity_postrun.json。

Exp19先单卡协议smoke与两tokenizer完整输入审计，再使用Qwen GPU0/1/2、Mistral4/5/6。8B开发用3/7，之后离线L1用0/1、旧任务回归2/4；启动前逐卡检查空闲，不终止其他用户进程，最高8卡同时使用。未发现Slurm命令，未修改任何调度配置。

原推理和MCP环境复用，不升级全局或旧虚拟环境。MCP1.30.0的ClientSession/stdio_client实际签名及真实集成检查通过。分析额外依赖仅装在本项目.venv，全部直接/传递pin见requirements-phase4-analysis-lock.txt，已有版本变化0。

初始DGX磁盘约47GB可用。PostgreSQL17.12项目内源码编译成功（官方SHA9cf136a703d8ee2f83465c43be4e9e8e7930c82b0bfba13be7e2537be769ac55）；初版无效configure参数失败后另开v2构建保留旧日志。Docker socket拒绝访问，没有sudo、系统服务或用户组变更。postgres-mcp的Python约束冲突被保留为失败安装候选，未安装进旧环境。

14B下载未完成，没有推理。DGX和本地部分权重及完整Range journal保留，不能作为已校验模型加载。公开下载不上传私人文件，不关闭TLS，不配置代理或改系统DNS；观测到的超时/重置不足以确定具体防火墙原因。

本轮结束已核查全部本项目模型服务PID退出，GPU计算进程列表为空，16卡均0MiB。实际时间、包版本、磁盘余量、PID及原始nvidia-smi输出见[final_remote_audit.json](final_remote_audit.json)。保留所有远程原始结果与断点，不清理旧研究成果。
