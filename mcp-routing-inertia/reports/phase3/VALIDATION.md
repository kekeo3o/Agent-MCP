# Phase III 验证记录

本文件记录实际检查；运行中的 GPU 推理结果另行补充，不把下载完成等同实验完成。

2026-12-09 本次 DGX 修复阶段：

- Windows 子项目：先设置项目内 `TEMP`/`TMP`，使用 `.venv/Scripts/python.exe -m pytest -q`，38 passed（2.26 秒）。其中 Phase III 定向测试 7 passed。
- Windows 父项目：同样设置项目内临时目录，使用父项目 `.venv/Scripts/python.exe -m pytest -q`，10 passed（46.40 秒）；一条 `PytestCacheWarning`，现有父项目 `.pytest_cache` 拒绝写入，不影响测试断言通过。未变更该目录权限。
- 新增下载修复、网络诊断、离线安装脚本及推理脚本通过 `py_compile`。
- `verify_prior()` 实际核验 1283 个 Phase I/II 既有文件，mismatches 为空；明细见 `prior_preservation.json`。
- 本地与 DGX 的 Qwen3-8B 全部权重及分词器文件通过固定官方版本哈希校验。远程完成文件：`model_download_completed.json`，14 个文件，共 16,397,459,696 字节。运输副本与官方 HF LFS SHA 一致；小文件额外检查 Git blob。
- 70 个 Linux/Python 3.11 依赖 wheel 全部完成官方 PyPI SHA 校验。DGX 的逐依赖离线缓存检查可安装 61 个，另 9 个通过 SSH 补齐；最终安装完成、依赖一致性与 CUDA 检查以相应完成文件为准。
- GPU 运行资源按用户授权：先 GPU0 单卡加载/吞吐检查，需要时在可用设备中最多使用 8 张；不终止其他用户进程。

随后 DGX 离线安装实际完成，`uv pip check` 检查 70 个包兼容性全部通过；PyTorch 实际版本 `2.6.0+cu124`，CUDA 12.4，GPU0 为 Tesla V100-SXM3-32GB / capability 7.0，FP16 矩阵乘法实际通过。原始记录见 `cuda_smoke.json`、`remote_installed_freeze.txt`、`offline_setup_completed.json`。

20 任务的 Qwen3-8B 协议 smoke 已在 GPU0 全部完成：480/480，推理错误 0，严格 JSON/数量/唯一候选 ID 检查 480/480 通过。完整原始输出、配置、环境、执行日志和完成文件均已从 DGX 同步回本地 `results/phase3/exp15/qwen3_8b/protocol_smoke20_v1/`。

## 本轮追加验证

- 子项目追加测试：49 passed，1.92秒；父项目：10 passed，45.39秒。TEMP/TMP和pytest缓存均显式指向子项目内。覆盖并行前缀解析、当前/未来信息排除、身份分组、完整/截尾排名、真实stdio、严格对象参数与原生tool-call批次解析。
- 再次核验1283个Phase I/II文件，mismatches=[]。当前审计见 prior_preservation.json。
- Qwen正式500步/300任务输出与本地分析已完成，4000评价行对应3600唯一payload，不将重复输入/菜单背景当独立样本；0正式非法输出。全部数据和原始配置已同步。
- 独立DynamicMCPBench真实数据1390任务7855步骤完成；K=All命中/退出不变量通过。100任务8B的800输出均合法。
- 1.7B和8B-v2真实Agent各50次公共trial均完成，无基础设施异常，官方成功均0；失败保留，不当作routing因果证据。
- 新增8B原生tools协议v3在结果前固定；3项parser单测与2项真实错误/调度占用区分测试通过。smoke实际10调用、0工具错误/非法动作，官方验证仍失败，固定50trial现已全部完成，官方成功7次；不依据结果继续换prompt。
- Mistral官方固定权重与原生tokenizer完整校验完成，72项隔离环境依赖检查通过。480条协议smoke完成，自由Top5有8条、自由Top10有11条格式不合规，grammar160条均合法；正式4000评价行均合法、0推理错误。公共300/扩展500本地分析均完成，固定两个家族10终点Holm已完成。
- 新增独立数据图由实际bootstrap_ci.csv生成，PNG/PDF均存在且PNG已视觉检查。最终产物、源代码SHA和每个必要文件哈希见 FINAL_DELIVERABLE_AUDIT.json。

工作区外缓存偏差见 DIAGNOSTIC_TOOL_CACHE_DEVIATION.md；旧uv解释器软链接偏差见 python_link_deviation.json。未删除外部缓存、未使用sudo或修改系统包。科学比较仍存在多重探索、数据选择、未核验替代路径与小样本局限，不能由单测通过推出科学假设成立。

两家族8个正式worker的实际推理源码、模型清单和作业文件SHA均独立复核一致，见 formal_model_source_integrity.json；原始Linux推理源码字节另外保存在source_snapshots，避免换行符造成版本不可追溯。


## 最终实际执行与同步

原生v3固定50次全部完成，0基础设施错误、0模型/传输异常trial、官方验证成功7次。额外11条独立smoke响应与正式449条响应一起，共460条客户端/执行服务请求响应逐条哈希一致；5个GPU生产者的源码SHA也均一致。6条worker目录已占用跳过为既有trial，不重跑，不计为新的模型失败；主协调器最终没有占用错误。

两个远程归档（Mistral与原生Agent）均完整下载、安全路径解包并复核SHA256。所有真实改变的sandbox文件字节与初末全文件hash保留，原始远程结果没有删除。最终DGX查询本项目GPU0–4均为0MiB，无本项目推理负载；其余卡也空闲。原始资源释放记录见gpu_release_audit.json及native_executor_v3_stopped.json。

原生AllTools最慢trial有45轮、38条输出触及1024token上限、34轮移除旧上下文组，未发生1800字符返回裁剪；这类执行协议/预算局限不能冒称routing因果损害。普通格式、工具语义、模型内容保真度与真正任务失败分别记录。

最终交付审计：15个主要分析运行的每样本结果、summary、metrics、bootstrap_ci、run_config、execution.log均齐全；15幅图均同时有PNG/PDF，新增两家族各20完整正反案例。最终49项子项目测试通过（1.87秒），父项目10项已通过；1283既有文件再核验无变化。见FINAL_DELIVERABLE_AUDIT.json。
