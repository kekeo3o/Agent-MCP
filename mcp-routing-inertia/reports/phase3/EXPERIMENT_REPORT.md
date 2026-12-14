# Phase III 实际实验报告

旧的`reports/EXPERIMENT_REPORT.md`等Phase I/II文件原样保留；本阶段所有新结果位于`results/phase3/`，报告位于`reports/phase3/`。

## Exp13：有限候选预算与Server扩散

复用旧完整排名，未重新调用模型。411任务1616步、完整官方分组映射；四个固定A/O身份配对步骤内平均，R1为主，其他表示是共享数据敏感性。BGE Cross Hit5净−5.54pp，Same+18.30pp；−20.79pp是同任务两组效应差，不是Cross绝对损害。详见SERVER_SPILLOVER_ANALYSIS。

描述语义匹配对照仍是描述性：BGE Cross旧−其他提升差约3.06名，159步/143任务；不能靠embedding匹配证明功能等价或因果Server机制。并行混合标签和单调用批次敏感性另外保存，不改变主分组。

## Exp14：身份、语义、分组和进度

64任务名称干预与三ID种子已运行；旧子串替换问题及随机组ID集合混淆已发现并保留，主张只依赖修正版本。前缀移除、匿名化和随机显示组都存在解释力。新增20任务8B身份消融、30任务8B candidate-blind进度以及生成式阶段对照均完成，样本小，P4未执行，不声称阶段真值。

## Exp15：更强生成式路由

Qwen3-8B和Mistral-7B-v0.3均在DGX完成480协议测试及500步/300任务正式面板，各4000评价行对应3600唯一正式输入。Mistral Cross参考Hit5净−6.625pp、固定10项Holm约p=0.002；Qwen−3.5pp、最终Holm约p=0.071。两者均Repeat受益而Same也受损，Cross−Same差异CI均跨0。支持局部历史惯性，未识别Server特有机制。详见LLM_SCALING_REPORT。

## Exp16：独立数据

DynamicMCPBench固定公开版本已完成7855步检索，BGE/Hybrid跨Server损害复现，BM25给出非损害反例。独立100任务8B的800输出完成，Cross40步平均效应0，精度不足。参见EXTERNAL_BENCHMARK_REPORT和所有逐样本完整排名。

## Exp17：真实执行

实际官方MCP stdio发现/调用、公开任务验证器与每trial恢复均已运行。1.7B与8B-v2各50次全失败；原生8B-v3另外50次中官方成功7次，AllTools/NoHistory/Identity各2/10、Full1/10、Recent0/10。所有同预算成功率差异CI含0，尚不能确认实际路由损害。460条执行服务/客户端响应（含独立smoke）哈希一致；合成两Server复制失败不当公开benchmark成功或安全证据。

## Exp18：门槛判断

未实施。现有证据足以继续理解局部候选可见性，但尚不足以宣称生成式/实际Agent损害稳定并提出有效中间件。没有虚构缓解收益。

## 统计与审查

task级5000次bootstrap、seed314159；同一步背景/菜单排列先平均；主要家族预固定Holm。正反20个新增8B完整案例与旧20案例均保留；案例选择不用于估计发生率，合理替代路径未执行验证。科学图均由真实结果绘制PNG/PDF。

## 运行和局限

DGX安装/模型传输/TLS与断点恢复见DGX_ENVIRONMENT和DGX_NETWORK_DIAGNOSIS。实际训练为零，无付费模型API。依赖与模型/数据SHA、原始响应、完整可见菜单、前缀、参数、真正MCP结果、错误及终止原因分别保存。少量开发单元测试为synthetic，未当正式benchmark。项目外缓存路径偏差已披露，不作从无外部写入的绝对声明。

当前研究决策见RESEARCH_FINDINGS；未完成项目不以提交后台任务代替完成。
