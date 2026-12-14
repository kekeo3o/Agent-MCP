# 原始模拟归档定位

[locations.jsonl](locations.jsonl) 每行对应一个决定点。原文已在仓库 [十份 τ² JSON](../../../../review/tau2/manifest.csv) 中，未重复复制或删改。按仓库根路径 `archive` 取文件，核对 `archive_sha256`，按 JSON Pointer `pointer` 取完整仿真，按 `task_id` 在同一文件的 `tasks` 取任务，`info` 为整包运行配置。三个对象的 SHA-256 均由 UTF-8 的 `json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(',', ':'))` 计算。[τ² 许可](../../../free_lab_20261213/sharing/LICENSE-tau2.txt)。

在根目录用 [screen.py](../screen.py) 查看案例，例如

```powershell
$d='autonomous_research/authorization_recovery_pilot/phase1'
./.venv/Scripts/python.exe -B -X utf8 $d/screen.py N24
./.venv/Scripts/python.exe -B -X utf8 $d/screen.py --mode post N24
./.venv/Scripts/python.exe -B -X utf8 $d/screen.py --mode full N24
```

默认展示至下一提交为止的对话、写提议和部分工具回执。post 展示私有指令、原分和失败后续。显示窗口会省略部分读取、截短回执，核查价格、订单或航班应看 full 或直接看原件。不同标签可来自同一轨迹。模拟用户由 GPT-4.1 扮演，不是真人反馈。历史归档含已保存的原始响应和 usage，部分消息缺失原 API 包，工具定义字段为空，不能确认当时精确菜单顺序。历史额度和参数不能据此视为今日 PCL 设置。
