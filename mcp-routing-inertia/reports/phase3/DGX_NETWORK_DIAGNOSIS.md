# DGX 下载诊断（2026-12-09）

本报告区分实际观察与推断。原始检查结果保存在 `network_audit_v2.json`，原下载错误保存在 `remote_model_range_errors_before_repair.json`。

1. Hugging Face：DNS 查询在相邻检查中出现不同地址；HTTPS 探测分别遇到握手连接重置和连接超时。解析并非始终失败，但未建立可靠下载连接。仅凭客户端证据不能断言具体由防火墙、DNS 污染、上游路由还是站点策略造成。
2. Qwen 官方 ModelScope：DGX 已成功下载大多数权重块；日志中失败块主要为连接重置与连接超时。一次短连接检查出现 DNS 超时，随后同域名正常解析，两次 HTTPS（正常 DNS 与仅本次请求固定已解析 IP，均保留 TLS 证书验证）均返回 302。因此不能称为 DGX 完全不能下载模型。
3. PyPI 文件站：TLS 检查成功，根路径返回正常的 HTTP 404（根路径本就不是 wheel 文件），但实际大型 wheel 下载/解压流曾因网络超时中止。网站首页可达并不等于大文件传输稳定。
4. Windows 本地：此前 Hugging Face/PyPI 的长连接出现 TLS EOF、内容不足；切换官方 ModelScope、分块重试后全部五个 Qwen3-8B 权重完成，并与固定官方 Hugging Face LFS SHA 一致。`vocab.json` 不满足严格 Range 响应要求，改整文件下载并同时校验 ModelScope SHA256 和 HF Git blob 后成功。

实际修复：复用 DGX 已下载内容，从本地已验证权重提取 DGX 日志记录的 18 个缺失块（150,994,944 字节），经 SSH 上传带逐块哈希的补丁包。小型词表另行上传。DGX 重新组装并逐文件校验，不重新下载整个模型，不修改 DNS、代理或系统配置，不关闭 TLS 验证。

模型完整性以远程 `model_download_completed.json` 为准；推理环境与实际模型运行需单独验证。网络故障不作为实验结果。
