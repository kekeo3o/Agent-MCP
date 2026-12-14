# DGX 环境与运行记录

本文用 `$DGX_ROOT` 表示历史远程工作区根目录。该目录下的模型和运行环境未纳入仓库。

2026-12-09。用户授权目录 `$DGX_ROOT`；先用 GPU0，按吞吐需要可扩展到最多 8 张空闲 GPU。

实际环境：Linux 5.4.0-216-generic / glibc 2.35，16 张 Tesla V100-SXM3-32GB，驱动 550.54.14，驱动显示 CUDA 能力 12.4；系统 nvcc 12.2。初检约 1.5 TiB CPU 内存。系统 Python 3.10.12，项目内另装 CPython 3.11.14，推理环境位于 `projects/mcp-routing-inertia/environments/phase3`。没有使用 sudo、系统 Python 安装或训练。没有发现可用 Slurm 命令；这并不证明服务器不存在其他资源管理规则。

Qwen3-8B 官方固定 HF revision `b968826d9c46dd6066d109eabc6255188de91218`；ModelScope 是相同哈希权重的公开运输来源。完整权重在 `models/qwen/qwen3-8b`，远程 14 文件共 16,397,459,696 字节全部校验通过。远程 manifest 的本地副本为 `dgx_model_download_manifest.json`。

实际安装与检查：70 项直接/传递依赖兼容性检查通过，PyTorch `2.6.0+cu124`、Transformers 4.51.3、Accelerate 1.6.0，完整版本见 `remote_installed_freeze.txt`。GPU0 的 CUDA 12.4 FP16 矩阵运算实测通过。

Qwen3-8B 已成功加载五个分片，加载后 PyTorch 分配 16,382,538,240 字节；初期批处理峰值 18,440,586,752 字节。采用 FP16、PyTorch SDPA 自动后端，不安装 FlashAttention。原始 `runtime_environment.json` 中 `torch.cuda.is_bf16_supported()` 返回 true，但这个默认查询可能包含软件仿真支持，不能据此声称 V100 有原生 BF16 硬件能力；实际推理始终为 FP16。

Qwen 20任务协议测试480/480完成，无推理错误和格式失败；正式500步/300任务也已完成并同步本地。这些工程合法性与参考工具匹配性能分别报告。

网络故障及修复见 `DGX_NETWORK_DIAGNOSIS.md`。所有权重已验证后才允许加载；`trust_remote_code=False`、只加载 safetensors、本地文件模式。工具文本作为实验数据，不执行其中指令。远程输入不含参考标签或未来轨迹，评价标签保留本地。

已有 MCP 环境 `environments/mcp-smoke` 使用官方 MCP 1.30.0 v1 API，Node 22.16.0 与官方 filesystem Server 2025.8.21；真实 stdio 已运行。它与新增 8B 推理环境分开。较小模型的 Agent pilot 不能代替 8B Router 的结果。

已披露偏差：最初 uv 安装 CPython 曾短暂创建项目外 `~/.local/bin/python3.11` 链接，核验其为本次新建项目解释器链接后仅移除了该链接；之后固定项目内 UV_PYTHON_BIN_DIR。原始记录为 `python_link_deviation.json`。不作“所有历史写入从未离开项目”的绝对声明。


## 第二模型家族与实际GPU

Mistral-7B-Instruct-v0.3 revision `c170c708c41dac9275d15a8fff4eca08d52bab71`，模型目录 `$DGX_ROOT/models/other-models/mistral7b-v03`。三个官方safetensors分片，约14.50GB；HF小配置/tokenizer保持原版，运输镜像只使用哈希一致字节。单独环境 `$DGX_ROOT/projects/mcp-routing-inertia/environments/phase3-mistral`，72个直接/传递固定依赖，增加sentencepiece0.2.0/protobuf5.29.4，未改Qwen的70包环境。见 requirements-phase3-mistral-lock.txt。

Qwen/Mistral正式生成式Router实际均在GPU1–4独立副本分片，单副本完整模型而非张量并行。Mistral smoke用GPU6；真实8B Agent用GPU0，曾同时最多5张卡工作。所有卡启动前检查当前占用；从未停止其他用户进程。原生Agent服务只绑定127.0.0.1:18770。

## 启动、日志、恢复、停止

以下命令在DGX的项目目录运行；已有输出名不可复用。启动前必须确认对应卡可用，并修改新运行名/配置GPU。例：

```bash
cd $DGX_ROOT/projects/mcp-routing-inertia/phase3
$DGX_ROOT/projects/mcp-routing-inertia/environments/phase3-mistral/bin/python scripts/parallel_mistral.py --jobs configs/formal500_top10.jsonl --name NEW_FORMAL_NAME --gpus 1 2 3 4
CUDA_VISIBLE_DEVICES=0 $DGX_ROOT/projects/mcp-routing-inertia/environments/phase3/bin/python scripts/phase3_remote_native_executor_server.py --gpu 0 --port 18770
$DGX_ROOT/projects/mcp-routing-inertia/environments/mcp-smoke/bin/python scripts/phase3_remote_agent_native_v3.py --name NEW_AGENT_NAME --config configs/phase3_agent_native_v3_pilot.json
```

原生服务脚本的默认服务session目录也不可覆盖；再次运行要先创建并冻结新的源代码/服务输出配置，不能直接覆盖已完成服务。真实执行客户端与服务端分属MCP/Transformers环境，通过本机回环通信，没有API密钥和付费连接。

```bash
tail -f logs/mistral_formal_launch_v1.log
cat reports/mistral_pipeline_status.json
cat results/exp15/mistral7b_v03/formal500_4gpu_v1/workers.json
tail -f results/exp15/mistral7b_v03/formal500_4gpu_v1/gpu1/execution.log
tail -f logs/native_agent_public10_v3.log
cat reports/final_archives_status.json
nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv
```

各worker目录含execution.log、jobs.jsonl、config.json与inference/progress.json。推理中断只按相同job/payload/model/config/source哈希缓存恢复，不补写失败输出或改菜单。恢复命令需使用该worker保存的jobs/config/out路径及原GPU：

```bash
CUDA_VISIBLE_DEVICES=1 $DGX_ROOT/projects/mcp-routing-inertia/environments/phase3-mistral/bin/python scripts/infer.py --model $DGX_ROOT/models/other-models/mistral7b-v03 --jobs SAVED_WORKER_JOBS --out SAVED_WORKER_OUT --config SAVED_WORKER_CONFIG
```

Agent恢复必须 `--resume`，完整trial直接读取，不重跑；若存在无result.json的部分sandbox，脚本拒绝复用，应保留并新建显式attempt，不当作新的独立重复。不要为追求成功而重试旧trial。

停止只针对核对过命令行的本项目PID，例如读取ready.json给出的服务PID后检查：

```bash
ps -p OWN_PID -o pid,args
# 确认确为本项目脚本及参数后：
kill -TERM OWN_PID
```

本次finalize_archives.py在固定native50trial完成后读取自身ready.json并验证 `/proc/PID/cmdline`，仅停止本项目原生服务。模型worker正常完成后退出；原始输出与checkpoint保留。远程报告目录生成mistral7b_all_raw_v1.tar.gz、agent_native_v3_all_raw.tar.gz，不含权重和完整未改动模板；已改变文件字节和初末全文件hash保留。下载后本地安全导入，归档SHA与同步完成情况以对应manifest为准。

HF直连故障、TLS重置和镜像断点传输问题的可观测证据见 DGX_NETWORK_DIAGNOSIS.md；未凭这些现象断言具体防火墙原因。第二次诊断工具默认uv缓存偏差另见 DIAGNOSTIC_TOOL_CACHE_DEVIATION.md。


## 原生Agent独立trial并行调度

Mistral正式推理完成并释放GPU后，在GPU1–4各加载相同FP16 Qwen副本（端口18771–18774），与原GPU0服务并行。任务、原生协议、Schema、模型权重、随机种子、45turn/30call/3次重检索/1024输出预算未变。只有生产者GPU、服务端口与日志位置变化；每条trial的model_outputs.jsonl记录实际endpoint，parallel_worker_gpu*_config.json记录源文件SHA与配置。

原trial目录的原子mkdir为唯一执行占用；已存在目录永不重跑。主串行进程遇到正在其他卡执行的trial会记录旧控制器“partial”异常并跳过，这些原始调度记录不删除。最终只聚合50个唯一(task,condition)的实际result.json；尚未完成/真正异常不能用占用消息冒充完成。parallel_completion.json及parallel_per_sample_results.json是完整聚合，原主进程的completion/per_sample文件保留。统计输出单列为qwen8b_native_public10_v3_parallel。不同GPU的时延只作描述性比较。

调度和完成守护源码：phase3_native_parallel_launch.py、phase3_native_parallel_worker.py、phase3_remote_finalize_archives_v2.py。各PID/端口见native_parallel_launch.json；最终守护等待所有50个结果及4个worker完成，再验证本项目服务cmdline并释放GPU0–4，不停止其他进程。


## 最终版本与资源状态

两个固定官方版本的HF cardData许可声明均为Apache-2.0；原始官方元数据路径、revision与文件SHA见model_licenses.json。所有本轮实际推理任务均已结束，GPU0–4占用为0MiB，已记录服务/worker PID均已消失；见gpu_release_audit.json。必要原始轨迹、日志、改变文件字节、配置与官方验证记录已完整回本地，17个补充运行日志位于results/phase3/runtime_logs/20261210。远程原始结果及模型权重保留，SSH通道已关闭。
