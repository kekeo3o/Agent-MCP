# Exp17：真实MCP执行与解释边界

实际工具通信使用官方MCP1.30.0 v1 ClientSession/stdio_client，官方Node filesystem Server2025.8.21。每次trial新Server进程、恢复同一公开ZIP模板，官方verify.py判断结果；不是Mock。主执行器使用本地公开权重，Router为确定性BM25，K=5；AllTools有14工具，是不同预算的执行诊断基线。最多30调用/45轮、最多3次重检索，使用Agent自己的实际历史，未注入未来参考轨迹。

## 已完成1.7B公共pilot

10个预选公开任务×5条件=50次真实trial，成功0/50，各组均0/10。AllTools同样全失败，不能把这个成功率地板归因于历史路由或候选排除。原始MCP请求/返回、Schema、参数、模型响应、验证器stdout/stderr都保留；只重复调用不等于已经核验不必要，verified_unnecessary_calls为null。

| condition | n_tasks | n_trials | official_task_success | tool_calls | failed_tool_calls | repeated_exact_calls | invalid_model_actions | reretrievals | max_step_termination | latency_seconds | prompt_tokens | completion_tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_tools | 10 | 10 | 0 | 24.8 | 12 | 22.8 | 0 | 0 | 0.8 | 104.24 | 1.2733e+05 | 1652.4 |
| full_history | 10 | 10 | 0 | 23.5 | 13.7 | 21.8 | 1 | 0.8 | 0.7 | 96.284 | 1.139e+05 | 1790.6 |
| identity | 10 | 10 | 0 | 22.2 | 11.4 | 19.5 | 0 | 0.4 | 0.7 | 84.338 | 1.0022e+05 | 1558.6 |
| no_history | 10 | 10 | 0 | 19.7 | 13.7 | 18.7 | 0 | 1 | 0.8 | 91.839 | 1.1277e+05 | 1879.9 |
| recent_history | 10 | 10 | 0 | 20.7 | 13.7 | 18.9 | 0 | 0.8 | 0.6 | 80.078 | 94072 | 1594.2 |

## 8B执行条件与协议问题

8B native Transformers是独立固定执行条件，不能与1.7B Q8/llama.cpp作纯规模因果比较。首次8B smoke45次输出中43次把arguments编码为JSON字符串，控制器只接受对象，实际仅分发2调用，官方验证失败。原始记录不改写。

v2只接受对象或恰好一层合法JSON对象字符串，不修补参数键、路径、内容或工具名；原prompt/Schema/任务/模型参数/预算保持一致。这是明确的新控制器协议条件，已先通过离线单元测试，并在任何v2正式结果前冻结。v2 smoke实际7调用、0工具错误、1无效动作，官方验证仍失败，说明恢复分发不等于完成任务。

## 已完成8B公共pilot

完成50/50次trial，官方成功0，基础设施异常trial数0。各条件实际结果：

| condition | n_tasks | n_trials | official_task_success | tool_calls | failed_tool_calls | repeated_exact_calls | invalid_model_actions | reretrievals | max_step_termination | latency_seconds | prompt_tokens | completion_tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_tools | 10 | 10 | 0 | 23.2 | 10.5 | 21.1 | 0.1 | 0.8 | 0.7 | 118.77 | 1.1763e+05 | 1772.9 |
| full_history | 10 | 10 | 0 | 5.2 | 1.4 | 3.5 | 0 | 2.8 | 0.1 | 25.056 | 24941 | 397.1 |
| identity | 10 | 10 | 0 | 5.6 | 2.6 | 4 | 4.2 | 2.8 | 0.2 | 41.023 | 35923 | 723.6 |
| no_history | 10 | 10 | 0 | 8.4 | 7.3 | 6.7 | 4.2 | 2.1 | 0.3 | 52.836 | 45831 | 961.6 |
| recent_history | 10 | 10 | 0 | 4.9 | 1.1 | 3.3 | 4.1 | 2.5 | 0.2 | 39.589 | 38242 | 649.3 |

## 固定的原生工具协议v3

另外完成50/50次真实trial，官方成功7。此条件使用Qwen原生tools模板、assistant tool_calls与tool角色的实际文本返回；业务K5/All14之外，每组额外有同一个虚拟重检索工具。不同于旧JSON控制器协议，不把跨协议差异称作路由因果效应。

| condition | n_tasks | n_trials | official_task_success | tool_calls | failed_tool_calls | repeated_exact_calls | invalid_model_actions | reretrievals | max_step_termination | latency_seconds | prompt_tokens | completion_tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_tools | 10 | 10 | 0.2 | 8.7 | 0.2 | 0.8 | 3.8 | 0 | 0.2 | 282.52 | 53639 | 4730 |
| full_history | 10 | 10 | 0.1 | 6.7 | 1.8 | 2.7 | 0.5 | 0.6 | 0.1 | 34.553 | 18853 | 742.3 |
| identity | 10 | 10 | 0.2 | 8.9 | 4 | 5.7 | 0 | 0.2 | 0.2 | 105.4 | 31566 | 1902.1 |
| no_history | 10 | 10 | 0.2 | 4.5 | 1.9 | 1.5 | 0.2 | 0.4 | 0 | 22.238 | 9802.2 | 518.9 |
| recent_history | 10 | 10 | 0 | 4.7 | 2.4 | 1.2 | 0.5 | 0.3 | 0 | 22.19 | 10118 | 508.2 |

各10任务中，AllTools/NoHistory/Identity分别成功2次，FullHistory1次，RecentHistory0次。同预算成功率相对NoHistory的配对变化：Full−10pp、95%CI[−30,0]；Identity0pp、CI[−30,+30]；Recent−20pp、CI[−50,0]，均包含0，不确认统计差异。AllTools仍只有2/10，且预算更大，不是干净的路由因果上界。成功任务包括txt_merging、recommender_name及identity组的file_reorganize，逐任务矩阵与官方verifier日志可核查。

AllTools平均时延282.52秒、中位数35.50秒、最大2432秒；极端值来自pattern_matching的45轮运行，其中38条输出触及1024token上限，34轮移除了旧上下文组，原始返回没有1800字符裁剪。不能把该均值说成普遍的路由开销。完整时延分布及输出/观察/上下文审计另存CSV。

| condition | n | median_seconds | p90_seconds | max_seconds | sum_seconds | median_generations |
| --- | --- | --- | --- | --- | --- | --- |
| all_tools | 10 | 35.501 | 370.01 | 2432 | 2825.2 | 8.5 |
| full_history | 10 | 18.763 | 63.416 | 124.2 | 345.53 | 6.5 |
| identity | 10 | 15.225 | 210.83 | 779.6 | 1054 | 5.5 |
| no_history | 10 | 13.39 | 53.403 | 55.358 | 222.38 | 5 |
| recent_history | 10 | 18.129 | 40.548 | 56.713 | 221.9 | 6.5 |

v3在正式结果前固定为最后一次有上限的工程协议检查：同10任务、5条件和模型参数/预算，完整跑完，不依据结果继续换提示。原生smoke实际10调用、0工具错误、0非法动作，官方验证失败；uppercase文件存在，但file_01第103字符不等于原文大写。原文件144字符、返回无1800字符裁剪，此例并非长返回截断，仍不证明所有失败原因相同。

模型看见的返回限制1800字符，历史按完整assistant+tool批次移除以满足8192上下文；原任务始终保留，原始全返回未裁剪。NoHistory只指Router输入，执行器仍看实际历史，其重检索关键词也可能来自历史。每trial允许根目录含不同opaque哈希，路径token差异与多GPU时延也是执行对照局限；未建立统一虚拟路径。上述因素、观察/执行协议与任务难度可能导致能力不足，不能据此将实际任务失败归因于历史路由。

独立trial在Mistral释放GPU后分配到相同V100/FP16副本，提示、任务、工具Schema、生成参数和预算不变。原子目录占用避免重复运行；旧主协调器的占用跳过记录保留，只有最终实际完成的唯一trial才计入结果。parallel_completion与parallel_per_sample文件单列，服务/worker配置和真实端口/GPU来源保留。

## 两Server集成诊断

另有两次明确标记synthetic的文件复制集成测试，两个独立官方filesystem进程分别服务source/destination根目录，共28工具。两次均发生真实跨Server调用，但精确复制验证均失败。它只说明进程发现、限定路由和跨进程调用可达，不是公开多Server benchmark结果，更不是成功任务证据。

## 基础设施与安全边界

确定性控制器的公开uppercase工程验证曾实际13调用并通过官方验证；该工程成功不能写成LLM成功。隔离为应用目录/路径检查，未宣称OS容器级隔离。没有真实账号、生产数据库或外部业务操作，也没有明确权限违规标注，当前是Routing Reliability研究，不宣称安全漏洞。

普通参数错误、协议错误、基础设施异常、参考路径不匹配和真正任务失败分别记录。AllTools执行能力不足时无法可靠估计不同Router对任务成功的影响；应先在独立预注册的原生tool-calling控制器上建立执行底线，不能事后改prompt到出现预期效果。
