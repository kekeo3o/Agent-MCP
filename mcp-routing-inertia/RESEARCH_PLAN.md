# History-Induced Routing Inertia：执行计划

本项目检验假设，不预设历史会导致惯性。公开参考轨迹的下一工具是已知可行选择，所有结果称为 reference-tool retrieval/matching。此子项目与父目录 synthetic MCP security lab 独立。

## 任务清单

- [x] 环境审计；项目内独立 Python 3.11 环境与依赖锁
- [x] 保存官方数据、工具 schema、README、版本和 SHA256
- [x] 检查真实轨迹结构；批次级前缀解析、排除日志、任务级划分
- [x] Exp 0 数据画像与图表
- [x] 单元测试：前缀无泄漏、并行不可见、指标、配对统计
- [x] BM25 / BGE-small / RRF；20 真实任务 smoke test
- [x] Exp 3/4 全部可用任务，原始排名、任务级 bootstrap、20 案例
- [x] ToolRet 下载、画像、Exp 1/2/5
- [x] 依据核心结果决定 Exp 6；本次未进入调参/部署验证阶段，原因见 exp6_decision.json
- [x] 中文报告、图表、最终测试、复现命令与限制

## 预先约定

不调用付费 API，不训练，不执行数据内代码或工具。下载只读取公开资源。候选集保持每任务原始 enabled_tools。无法匹配完整 schema 的任务不能被当作完整描述实验；另行标注。同一 assistant 工具调用消息是一个批次，只有全部返回后才能进入后续前缀；无法可靠对应的轨迹排除并记原因。当前调用参数、返回、未来 assistant 内容、GTFA_CLAIMS 永不进入输入。历史自然语言保留用于审查，默认路由仅使用请求和已完成工具交互。

检索确定性 tie break 按工具 ID。并行目标按集合评价，Recall 与 Hit 分开。Repeat/Switch 主分组用目标集合与最近批次集合的关系，并保留 mixed 标签。开发/测试按 task_id 固定哈希切分。主比较 H0 vs H1/H3/H5，其他均为探索；bootstrap 以任务为抽样单位。所有重复随机采样用种子 0、1、2；确定性检索不通过重复相同输入伪造多次独立实验。任何截断都保存长度与标志，用户任务优先保留。

## 资源与状态

2026-12-07：Windows 11 10.0.26200；Python 3.11.14；RTX 2060 6GB；驱动 566.36，CUDA driver capability 12.7；16GB RAM，初始空闲约5GB；F盘空闲约138GB。git 不在 PATH，根目录没有 .git；不能声称存在项目 git commit，改为保存源码哈希。

Phase 1 实际完成：下载500条Atlas、7961条ToolRet queries、44453条tools；恢复历史gist真实schema；496条Atlas任务通过严格候选/批次校验；411条任务完整候选名称匹配307工具快照。Exp0图表已生成。早期子项目pytest路径问题已通过独立pytest.ini修复；最终当前parent/research测试各10项通过。独立BM25预检与统一smoke管线304条配对排名完全一致，模型输入无超长送入、向量L2范数正确。命令与原始日志见results和reports。

Phase 2/3 实际完成：atlas_full_v2运行全部符合条件任务，398520条条件记录；toolret_full运行500条查询、3种候选构造、6种规模、3种检索器，69000条规模记录；Exp2真实schema六视角完成36486条记录。工具名称重复采样条件不被算作独立模型试验。4536组task-level bootstrap、24个含原始历史与schema的案例、132840条逻辑模型输入长度审计均已完成；无用户任务截断，无单路输入超过512 token。完整BM25交叉核对18243行、Exp2/H0核对6081行均0排名差异。

本次观察到离线排名惯性，但H5的Switch平均损害未获跨独立检索器支持；Exp6不运行，不宣称有效mitigation。H1/H4的身份信息条件与H5交互内容条件不能混称；去重/去名称等诊断有大量截断后相同输入，需要谨慎解释。详细真实数值见reports/RESEARCH_FINDINGS.md。没有本地生成LLM Router或真实MCP Agent rollout结果。
