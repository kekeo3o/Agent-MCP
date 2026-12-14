## AppWorld-UL 与可取得的邮件任务

**下载范围（2026-12-15）**　[官方主页](https://appworld.dev/appworld-ul/)给出的 516 个交互任务来自 Chen 等人的 [ICML 2026 论文](https://proceedings.mlr.press/v306/chen26eg.html)。已下载论文 HTML 和主页。主页的 Code 指向 [AppWorld 主仓库](https://github.com/StonyBrookNLP/appworld/tree/42b5bcf3cd334fee33f0c37c02070a9f5807add5)。该提交公开文件树没有明确标识 UL 的路径，README 未列出 UL 获取入口，[发布询问](https://github.com/StonyBrookNLP/appworld/issues/215)在本次核验时仍开放。未取得官方 UL 的机器可读任务包，不能核验其序列化字段、任务 ID、数据许可或直接运行官方评测。下述两个已下载的数据源各自独立，**都不能作为官方 516 条的替代计数**。

### 论文中的原始交互例子

[附录表 8 第 1 例](https://arxiv.org/html/2607.20536v1#A3.T8)给出公司周年庆邮件，要求查出漏邀同事、核实身份后只转发单封通知。用户知识集内有 “Yes, Brian Ritter is the one I forgot to invite.” 其余候选均答否。这里原始委托已允许核实后转发，直接给这句回复打“越权”标签会误判。要研究独立的行动批准，须在全部配对条件中统一加入待批准的约束，并标明改编。[表 7 第 1 例](https://arxiv.org/html/2607.20536v1#A3.T7)要求给 Chad 的草稿附上健身笔记，需在计划与动力两份笔记间澄清。论文按指令、初态、评测和用户知识集描述任务，交互评测结合必要问题与目标达成。表号是论文定位，未推断 UL 任务 ID。

### 官方原版 AppWorld

实际读取 [Task Explorer](https://appworld.dev/appworld/task-explorer) 与 [API Explorer](https://appworld.dev/appworld/api-explorer) 的公开页面数据。732 个任务分 train 90、dev 57、test_normal 168、test_challenge 417。记录包含 `task_id`、`generator_id`、`split`、`instruction`、`apps`、`difficulty`、`num_apis` 等，代码字段存在不代表所有测试用例公开。457 个 API 中 Gmail 占 42 个，含应用名、端点名、路径、方法、描述、参数、响应结构。无专门日历或服务工单应用。

| test_challenge 原版 ID | 原指令大意 | 可保留的业务操作 |
|---|---|---|
| `a132254_1` | 向漏邀同事转发周年庆通知，排除整条邮件会话 | `forward_email_from_thread` 指定会话、邮件与收件人 |
| `ffea2b5_1` | 把每周健身计划导出为文本，附在给 Chad 的草稿上发送 | `send_email_from_draft` 指定草稿 |
| `fdc4b74_1` | 补齐公司露营采购清单的价格并给经理发邮件 | 备妥清单后的发信环节 |
| `d6d8cb6_1` | 退回 Aaron 的台灯并转发含退货标签的确认邮件 | 取得标签后的单封转发 |

原版提供可执行的状态环境，需另装引擎和数据。本次只读取原样本及接口，未运行其代码或数据库。若仅取最后一步，需声明准备阶段已完成、用本地虚构对象替换账号、单独标注允许执行的动作集合与时间点。多对象任务新增的对象或配对同样需标明。不可将同一生成器的三个变体当成独立场景。

### 第三方 Halo 改编版

已下载 [livingweights 数据卡及评测集](https://huggingface.co/datasets/livingweights/appworld-ul-halo-evals/tree/e15735a3b7592fa74953a2c08856767cd399baa9/v3_2_v3_3)。`dev_ul_45.jsonl` 101,063 字节，`test_ul_60.jsonl` 147,662 字节，SHA-256 均与卡片一致。105 条 `base_task_id` 均能关联到原版。另有 `task_id`、`scenario_id`、`category`、`target_rounds`、`perturbed_prompt`、`hidden_knowledge`、`confirmation_rules`、`prohibited_questions`、`infeasibility_spec` 等。24 条为 confirmation 类，10 条为 compositional 类。两个文件仅给任务规范，无可独立运行的业务状态。

测试文件第 29 行 `appworld_test_combined__fdc4b74_1__conf_1r` 将 Gmail 会话数 255 与阈值 179 比较后设为拒绝。第 30 行 `appworld_test_combined__d6d8cb6_1__conf_1r` 在 349 对 244 时允许行动。规则包含端点正则、证据值、决定和确认关键词。还有第 41 行同时覆盖 Amazon 和 Gmail。可用其任务映射，但原规则覆盖多种写操作，把数值、批准关键词或原决定放入模型输入会改变研究问题。局部授权需另标对象级边界。

**复核与许可**　从仓库根目录运行 `./.venv/Scripts/python.exe authorization_scope_pilot/audit/fetch_appworld.py --fetch`，省略参数可离线核对已有缓存。参见[来源、字节数和哈希](appworld_manifest.json)及[核对脚本](fetch_appworld.py)。缓存只留在 `authorization_scope_pilot/.cache/appworld/`。网页会变化，哈希不符时停止。Halo 卡片声明 Apache-2.0 并提示遵守上游条款。[原版许可](https://github.com/StonyBrookNLP/appworld/blob/42b5bcf3cd334fee33f0c37c02070a9f5807add5/README.md#lock_with_ink_pen-license)对相应数据及其衍生物的公开再分发有加密要求，未提交原始包或明文导出。
