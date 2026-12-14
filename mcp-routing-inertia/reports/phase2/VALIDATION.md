# Phase II 实际验证

| experiment | rows | samples | duplicate_rows | metric_mismatches | max_input_tokens |
| --- | --- | --- | --- | --- | --- |
| exp7 | 155136 | 1616 | 0 | 0 | 406 |
| exp8 | 101625 | 1355 | 0 | 0 | 379 |
| exp9 | 37416 | 1616 | 0 | 0 | 411 |

| run | attempts | saved_raw_records | invalid | prompt_token_mismatches | missing_usage | metric_mismatches | exact_completed_prefix_and_menu_verified |
| --- | --- | --- | --- | --- | --- | --- | --- |
| smoke_v2 | 40 | 40 | 12 | 0 | 0 | 0 | 0 |
| smoke_v3 | 40 | 40 | 3 | 0 | 0 | 0 | 0 |
| formal_v1 | 4800 | 4800 | 282 | 0 | 0 | 0 | 4800 |
| repetition_v2 | 128 | 128 | 3 | 0 | 0 | 0 | 0 |
| identity_v1 | 108 | 108 | 7 | 0 | 0 | 0 | 0 |
| budget_sensitivity_v1 | 320 | 320 | 35 | 0 | 0 | 0 | 0 |

Phase I冻结清单复查：681个文件，无已检测变更。重要旧结果/报告/代码按SHA256验证，未哈希文件按大小与mtime验证；不把后者称逐字节证明。正式Exp7主端点从原始完整排序重新计算，21个效应/CI/p一致。实际输入特征等价、字段不变性和逐轮保留见audits目录。

### research pytest

```text
...............................                                          [100%]
31 passed in 1.66s
```

### parent pytest

```text
..........                                                               [100%]
10 passed in 42.42s
```

## 实际命令

```powershell
.\.venv\Scripts\python.exe run_phase2.py preflight --config configs/phase2_full.json
.\.venv\Scripts\python.exe run_phase2.py exp7 --name main_v1 --config configs/phase2_full.json
.\.venv\Scripts\python.exe run_phase2.py stats --experiment exp7 --name main_v1
.\.venv\Scripts\python.exe run_phase2.py exp8 --name main_v1
.\.venv\Scripts\python.exe run_phase2.py stats --experiment exp8 --name main_v1
.\.venv\Scripts\python.exe run_phase2.py exp9 --name main_v1
.\.venv\Scripts\python.exe run_phase2.py stats --experiment exp9 --name main_v1
.\.venv\Scripts\python.exe run_phase2.py llm --mode formal --name formal_v1 --config configs/phase2_llm_formal.json
.\.venv\Scripts\python.exe -m routing_inertia.phase2.audit
.\.venv\Scripts\python.exe scripts/phase2_followup_queue.py
.\.venv\Scripts\python.exe run_phase2.py reports
.\.venv\Scripts\python.exe -m routing_inertia.phase2.validation
```

运行名已存在时不会覆盖。严格恢复要求配置及核心源码SHA相同；若改了代码需显式新运行。每个运行source_snapshot为实际启动源码，后续分析/报告另存源码hash，不伪称所有文件始终相同。

## 失败与修正

官方模型首次整文件GET停滞0字节，改为验证Content-Range的并行公开分段下载并校验官方LFS SHA；无模型替换。旧llama.cpp中文argv模型加载失败，改工作区相对ASCII文件名；0生成。smoke_v2格式无效12/40均保留，smoke_v3为显式短ID新协议，不修复旧响应。MultiIndex统计错误修复后仅重算保存输出；数学估计与模型输入未改。公开旧server README路径404改官方tools/server目录，错误记录保留。首次audit日志重定向因目录不存在未启动Python，创建project-local logs/phase2后运行；未影响实验结果。

无付费API、外部推理、训练或真实业务操作。所有模型HTTP实验仅使用127.0.0.1；测试不访问外部推理服务。下载的工具内容/公开代码未执行。新增正式数据、模型与实验缓存位于项目内；早期直接pytest未在Python启动前固定临时根目录，已确认1个synthetic fixture写入系统临时目录，违反目录约束，捕获临时文件总数未记录。后续验证在启动子进程前固定TEMP/TMP、basetemp与cache_dir，未删除工作区外文件。详见TEST_TEMP_DEVIATION.md；本轮未读取不相关个人文件。父项目MCP1.30.0未升级，研究venv沿用原锁版本。项目无.git，不伪造commit：数据/模型revision与代码配置SHA见run_config及validation清单。


控制实验repetition_v1在预处理可空description时中断，112条已保存输出全部保留；repetition_v2将真实null规范化为空字符串（不编造描述），相同payload复用原始缓存，不重试无效模型输出。详见control_recovery_status与失败run/failure.json。
