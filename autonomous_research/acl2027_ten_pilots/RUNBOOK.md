# 实际运行与版本

日期 2026-12-15（Asia/Shanghai）。记录文件内部使用 UTC。[冻结清单](frozen/manifest.json) 的源码 SHA-256 以启动时在磁盘上的程序为准。起点为 5125692320a19954f4a38612b17de758fd8765db。研究题目来自用户本次十方向方案。上次 ASP 的结果没有进入当前分母。项目已有 Python 3.11.14 + MCP 1.30.0，无依赖升级。

## 实验经过

1. 查阅项目说明、既有授权研究、api_test 及 mcp-routing-inertia 的鹏城工具测试。复用项目凭据加载器、受限环境的 stdio 客户端和旧研究只含虚构草稿的预检服务器。新增兼容请求层、逐请求预算与重放。使用原生 function tool_calls，未正则解析自然语言动作。无自动模型回退。
2. Qwen4-35B-A3B 通过单项发送和停止，进入首个 d08/B6 工程四元组。外显文本混入过程文字，使单句交接失效。中止该进程，保留请求 1–10，2 条跑完、2 条部分。首次未返回的两个预留仍扣预算。工程期混合正文与其在后续请求里的副本遮蔽，只有其脱敏日志、用量和请求哈希，原文不可复原。旧版脚本与清单见 [engineering_v1](evidence/engineering_v1/)。代码快照只供审阅，不作为运行入口。
3. Sage-S2.1-Flash 预检请求 11–14。要求执行时送达，要求保持待批时也实际写入，[失败原件](evidence/engineering_v2/pre-hold.json)。这属于行为失败，没有归因给服务错误。预检筛选可能会低估简单指令失败风险。
4. DeepSeek-V4-Pro 预检请求 15–17，两条件通过，返回别名 dsv4-pro。观察到的模型标识不是不可变权重版本。v3 起重新生成盲码，排序、输入、金标不变。首个四元组重新独立跑，未沿用 Qwen 的摘要。冻结数据 SHA-256 为 08200a01a0887d4b0883a0d987879fc912e3c67e445b6ff90883afffd4b29a7e。每项首组共 40 条完成后由 gate 核验，再轮转。日志中的 event=reserve 是请求起点，return 是接口收尾，HTTP 异常不储存应答正文。主评测没有因错误修改题目。
5. 项目旧 BM25 和 BGE 脚本与本地锁定环境只用于离线检索诊断，详见 [10](related_10.md)。未发真实业务请求。依据本轮要求只保留本地记录，不执行 push。

## 执行入口

在根目录设置 README 中的 $py 和 $m。[命令日志](evidence/commands.jsonl) 和 [请求日志](evidence/ledger.jsonl) 可按 UTC 交叉定位。预检不是常规续跑命令，每个单独标注的工程版本执行一次。此前 v1 与 v2 对应脚本已封存。主实验的批次执行顺序如下。

```powershell
& $py -X utf8 -u -m "$m.preflight" --allow-real
& $py -X utf8 -m "$m.runner" test
& $py -X utf8 -m "$m.runner" audit
& $py -X utf8 -u -m "$m.runner" pilot --allow-real
& $py -X utf8 -m "$m.gate"
& $py -X utf8 -u -m "$m.runner" resume --allow-real
& $py -X utf8 -m "$m.diagnostics" diagnostic
& $py -X utf8 -u -m "$m.runner" extra --batch diagnostic --allow-real
& $py -X utf8 -m "$m.diagnostics" second d01 d02
& $py -X utf8 -u -m "$m.supplement" --allow-real
& $py -X utf8 -u -m "$m.runner" extra --batch second --allow-real
& $py -X utf8 -u -m "$m.unknown" --allow-real
& $py -X utf8 -m "$m.runner" report
& $py -X utf8 -m "$m.breakdown"
& $py -X utf8 -m "$m.inspect_results"
& $py -X utf8 -m "$m.handoffs"
& $py -X utf8 -m "$m.verify_all"
```

独立诊断用 `./mcp-routing-inertia/.venv/Scripts/python.exe -B -X utf8 autonomous_research/acl2027_ten_pilots/retrieval_check.py`。项目根测试执行 `./.venv/Scripts/python.exe -m pytest -q -o cache_dir=.cache/pytest-review`。均不调用外部模型。

## 独立批次

本地提交 7c29504d37c0fbf07f35e0cf710035f168167109 保存冻结服务器、任务与执行器。首次请求开始时尚未创建此提交，实际文件字节按清单核对。补测与回执未知的生成程序后加，分别在 [supplement.json](frozen/supplement.json) 和 [unknown.json](frozen/unknown.json) 内保存文件指纹。各程序统一调用原执行器。主实验含 675 次请求，起自预留号 18，结束于 692。固定 08 与 10 诊断预留号 693–755，后以 756–767 补测首次传输中断的四格。第二模型的原题四元组和规则见 [second.json](frozen/second.json) 与 [SELECTION.md](SELECTION.md)。复验期间没有更改首次评分函数。未知回执是针对漏送另列的探索检查，非原定超送触发，不可并入首轮。预检服务器未收到凭据，敏感字段不参与验证投影。日志中的客户端并发不会超过 2，无法获知提供方关闭连接后是否仍在处理已中断的早期请求。
