# 生成式重复与匿名ID迁移对照

所有任务按固定hash从正式面板选取，未按命中/惯性事件筛选。重复仅指同一个身份标签的文本重复，不是额外执行。固定A/O；两次模型输入相同的n=0对照不作独立证据。这里是小面板内部探索，不是跨模型普遍性验证。

## 8个Switch的重复

| control | identity_truncated | metric | effect | ci_low | ci_high | n |
| --- | --- | --- | --- | --- | --- | --- |
| neutral | False | hit@5 | 0.2500 | 0.0000 | 0.6250 | 8 |
| neutral | False | previous_exposure@5 | 0.6250 | 0.2500 | 0.8750 | 8 |
| neutral | False | intervention_exposure5_gain | — | — | — | 0 |
| old | False | hit@5 | 0.3750 | 0.1250 | 0.7500 | 8 |
| old | False | previous_exposure@5 | 0.8750 | 0.6250 | 1.0000 | 8 |
| old | False | intervention_exposure5_gain | 0.2500 | 0.0000 | 0.5000 | 8 |
| query_word | False | hit@5 | 0.2500 | 0.0000 | 0.6250 | 8 |
| query_word | False | previous_exposure@5 | 0.6250 | 0.2500 | 0.8750 | 8 |
| query_word | False | intervention_exposure5_gain | — | — | — | 0 |
| unrelated | False | hit@5 | 0.5000 | 0.1250 | 0.8750 | 8 |
| unrelated | False | previous_exposure@5 | 0.6250 | 0.3750 | 0.8750 | 8 |
| unrelated | False | intervention_exposure5_gain | 0.1250 | -0.2500 | 0.5000 | 8 |

这8例的全部条件Hit@1均为0，存在明显地板效应，不能据此推断身份不会造成额外损害；也不能用128条件记录当128个独立样本。旧工具Top5暴露可增加，但参考Hit@5没有稳定单调损害模式。低词汇重合候选本身的暴露另算，不以旧工具暴露变化替代它。“unrelated”只是控制代码名，不是经过人工确认的功能无关标签。未截断与截断分开输出，置信区间很宽。

## 匿名ID：3Repeat/3Switch、3映射种子

| subgroup | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- |
| repeat | hit@1 | -11.1111 | -66.6667 | 33.3333 | 3 | 3 |
| repeat | hit@1 | -44.4444 | -100.0000 | 0.0000 | 3 | 3 |
| repeat | hit@5 | 11.1111 | 0.0000 | 33.3333 | 3 | 3 |
| repeat | hit@5 | -0.0000 | -33.3333 | 33.3333 | 3 | 3 |
| switch | hit@1 | 0.0000 | 0.0000 | 0.0000 | 3 | 3 |
| switch | hit@1 | -11.1111 | -33.3333 | 0.0000 | 3 | 3 |
| switch | hit@5 | -33.3333 | -100.0000 | 0.0000 | 3 | 3 |
| switch | hit@5 | -22.2222 | -66.6667 | 0.0000 | 3 | 3 |
| repeat | hit@1 | 0.0000 | 0.0000 | 0.0000 | 3 | 3 |
| repeat | hit@1 | 0.0000 | 0.0000 | 0.0000 | 3 | 3 |
| repeat | hit@5 | 22.2222 | 0.0000 | 33.3333 | 3 | 3 |
| repeat | hit@5 | -11.1111 | -33.3333 | 0.0000 | 3 | 3 |
| switch | hit@1 | -11.1111 | -33.3333 | 0.0000 | 3 | 3 |
| switch | hit@1 | -11.1111 | -33.3333 | 0.0000 | 3 | 3 |
| switch | hit@5 | 22.2222 | 0.0000 | 33.3333 | 3 | 3 |
| switch | hit@5 | 33.3333 | 0.0000 | 66.6667 | 3 | 3 |

每步骤先平均三个映射种子，每组只有3个独立任务。隐藏原名与保留原名的绝对分数不能直接归因身份偏差；应分别比较同一菜单版本的previous/none/unrelated。名称在描述/A/O残留有计数，随机ID仍会字符串匹配。当前小样本不支持强结论，也不应把某个孤立大差值称新机制。

## 恢复与长度控制

```json
{
  "partial_old_rows": 112,
  "paired_rows": 112,
  "same_payload_cache_keys": 112,
  "identical_first_outputs": 112,
  "reused_cached_rows": 112,
  "new_run_total_cache_hits": 115,
  "new_run_fresh_requests": 13
}
```

原repetition_v1在可空描述处中断，112条首输出保留。新v2不修改其prompt或输出，相同payload复用缓存；真实null保持无描述，不编写替代说明。

| representation | median | max |
| --- | --- | --- |
| bge_fields | 232.0000 | 273 |
| length_matched | 80.5000 | 131 |

长度填充匹配字段token数，不保证序列化后的整个模型prompt严格等长；JSON转义与token边界仍有差异，以上为实际输入范围，不能把它叫纯长度因果试验。该20任务子集用于敏感性，而非新的独立确认。
