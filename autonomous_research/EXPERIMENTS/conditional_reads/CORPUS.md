# 公开题源检查

HotpotQA distractor 验证集来自数据集固定版本，7,405 行。Bridge 有 5,918 行，comparison 有 1,487 行，其中回答 yes/no 的有 458 行。按大小写不敏感的整词 `both` 和官方答案分层，yes/both、no/both、yes/其余、no/其余分别为 165、151、60、82 行。源文件按 SHA-256 校验。原始 CMU 下载地址在本机 DNS 解析失败，改用 Hugging Face 上的固定版本。[数据与许可](https://hotpotqa.github.io/) · [所用发布版本](https://huggingface.co/datasets/hotpotqa/hotpot_qa/tree/1908d6afbbead072334abe2965f91bd2709910ab) · [样本生成脚本](corpus.py)

按各层内部 ID 的哈希排序，抽取 no/both 24 道、其余各 8 道。单个 AI 审读者阅读 48 道问题，并阅读 no/both 组的全部官方支持句，给出可复查的语义标记。审读者知道分层和答案。主分组区分两个对象上的同一谓词、两个对象间的关系、不同谓词及歧义。对负例中的同一谓词，另标其中一条来源是否给出明确反例。此处接受明确否定、同一分类轴互斥值或可直接计算的数值矛盾。对未列出的职业、其他国籍、音乐流派和兼任经历保留未知。需要额外约定的边界另标 qualified。 `annotation.csv` 按 index 关联 ID；数据与摘录来源为 Yang 等人的 HotpotQA，CC BY-SA 4.0，保留来源与许可。[样本与原文出处](corpus_sample.json) · [逐条标注与判断依据](annotation.csv)

24 道 no/both 中，21 道问同一谓词、2 道比较关系、1 道连词有歧义。在 21 道中，6 道有可辩护的单来源反证、4 道依赖更强解释、11 道仅凭给定支持句不能确证单来源反证。例如序号 8 给出 1950 年，足以排除十九世纪；序号 14 只列另一人的导演和演员身份，没有排除摄影。若把行政分类、作品类型和物种数语义也视为需要领域约定，序号 9、12、18 会退出严格组，余 3 道。32 道含 both 的抽样里还包含三道跨对象关系；序号 33 显示没有 both 也可以表达合取。48 道是分层抽查，不能对四层等权汇总后外推总体。

这组数据可为“同样两个对象，是否需要两次读取”提供自然语言种子，但不能单独提供工具访问日志、用户对速度和成本的偏好，或复核义务。完整 HotpotQA 任务另有支持句评分；仅答对 yes/no 并不等于完成官方解释任务。因此停止把官方标注的两份材料直接视作冗余调用标签。后续封闭字段实验只考察证据可判定时的 Agent 行为。复算命令为 `./mcp-routing-inertia/.venv/Scripts/python.exe autonomous_research/EXPERIMENTS/conditional_reads/corpus.py`，从工作区根目录执行。
