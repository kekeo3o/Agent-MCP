# Phase 0 · 实验能区分哪些解释

[六篇对照和作者仓库](RELATED.md) · [初始实验版本](../EXPERIMENT_PLAN.md) · [资源复查](preflight.json)

六篇中，条件备用、跨字段依赖、策略性的提问、审批绑定都已有强先例。最需要排除的解释是一次完整复述足够、模型只是被模拟器和工具误导、改动只涉及卡号或对象绑定。暂未查到六者完整覆盖同一拒绝后按写前许可与询问成本配对的实验，允许做小样本反证。没有对其余论文进行新一轮检索。全历史对照采用 Drift-Bench++ 作者的逐项记忆、更新依赖和提交前检查思路。另将可执行作者守卫与同一批真实提议对齐，不能用一条 yes 正则代表作者最强方法。

## 工程边界

* [根平台](../../../README.md)已有 MCP v1 真 stdio、模拟内部记录、原生工具调用和独立试次。旧评估只识别两种固定请求，邮件或员工读取没有业务拒绝与动态改意。保留原实现，用根测试回归。此轮不把失败归因于 MCP。
* [τ²](https://github.com/sierra-research/tau2-bench) 的 [十份模拟归档](../../../review/tau2/manifest.csv)含真实代理与模拟用户往来、写入回执、官方奖励。查新来源在 Banking 分支独立核实。语料按 MIT 上游许可，见[版权文本](../../free_lab_20261213/sharing/LICENSE-tau2.txt)。从 [既有锁定环境](../../information_fidelity/exp1_inspect/requirements-lock.txt)调用原工具，核对源码与上轮共享 SHA 一致，子进程禁网，无模型环境变量。业务快照为最小化的虚构记录。受控只验证这一组写接口，无法衡量查找商品、鉴权、原始 Agent 全流程或整个官方成功率。
* [AppWorld 执行矩阵](../../free_lab_20261213/substitutes/REPORT.md)能测来源与终态，但已有曲库脚本没有拒绝后的新用户授权。[MCP-Universe 本地任务](../../../mcp-universe-lab/BENCHMARK_REPORT.md)以静态文件、数值验收为主，没有自然协商。MultiWOZ 有失败重订，既有[文字与目标冲突](../../free_lab_20261213/dialogue/REPORT.md)且无逐笔真实写回执。不补作自然样本。
* [已有实验平台协议测试](../../../mcp-universe-lab/API_COMPATIBILITY.md)中四种会话均通过、且当前目录可见的两个候选为 DeepSeek-V4-Pro、GLM-5.3。现有 PCL 私有加载器只在控制进程读密钥，复用 Chat Completions，httpx 原始 JSON 留证，HTTPS 直连、不重试、不转发。授权来源为本轮明确要求真实双模型小实验。按[令牌用量接口](https://doc.newapi.pro/en/api/token-usage/)只读复核，令牌未单独限额，账户余额及实际费用不可据此推断。按[配置](../config.json)限额。首次预检只发 GET。未用 GPU 或购买额度。
