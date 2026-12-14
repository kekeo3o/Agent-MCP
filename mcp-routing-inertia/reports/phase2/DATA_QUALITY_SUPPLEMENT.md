# Schema匹配与自然语言描述完整性

官方历史catalog共307工具，其中13项description为null/空；完整Schema-name匹配的411任务实际使用其中5项，涉及115任务。296任务所有候选具有非空自然语言description。参数Schema/name是真实来源，null不被补写成虚构描述；“Schema匹配”仅表示真实目录存在对应定义，不等于自然语言描述非空。L3描述视图只使用实际非空内容，缺失时为空，其信息量及有效条件等价必须单独判断。

{
  "catalog_tools": 307,
  "null_or_blank_descriptions": [
    "alchemy_fetchTokenPriceBySymbol",
    "alchemy_fetchTokenPriceByAddress",
    "alchemy_fetchTokenPriceHistoryBySymbol",
    "alchemy_fetchTokenPriceHistoryByTimeFrame",
    "alchemy_fetchTokensOwnedByMultichainAddresses",
    "alchemy_fetchAddressTransactionHistory",
    "alchemy_fetchTransfers",
    "alchemy_fetchNftsOwnedByMultichainAddresses",
    "alchemy_fetchNftContractDataByMultichainAddress",
    "pubmed_search_pubmed_key_words",
    "pubmed_search_pubmed_advanced",
    "pubmed_get_pubmed_article_metadata",
    "pubmed_download_pubmed_pdf"
  ],
  "nullable_in_used_full_schema_menus": [
    "alchemy_fetchTokenPriceHistoryBySymbol",
    "pubmed_download_pubmed_pdf",
    "pubmed_get_pubmed_article_metadata",
    "pubmed_search_pubmed_advanced",
    "pubmed_search_pubmed_key_words"
  ],
  "tasks_with_nullable_description": 115,
  "schema_matched_tasks": 411,
  "interpretation": "Catalog name/schema availability does not imply every tool has nonempty natural-language description. Preserve true nulls; use empty text plus real name/schema, never fabricate."
}

## 明确分开的数据质量子集

| description_cohort | router | subgroup | factor | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| all_nonempty_descriptions | bge | repeat | I | hit@1 | 6.4767 | 2.8437 | 10.4291 | 193 | 125 |
| all_nonempty_descriptions | bge | switch | I | hit@1 | -1.9330 | -3.3317 | -0.5741 | 970 | 296 |
| all_nonempty_descriptions | bm25 | repeat | I | hit@1 | 25.2591 | 19.6051 | 30.7793 | 193 | 125 |
| all_nonempty_descriptions | bm25 | switch | I | hit@1 | -2.9124 | -3.9544 | -1.9093 | 970 | 296 |
| all_nonempty_descriptions | hybrid | repeat | I | hit@1 | 15.9326 | 11.0496 | 21.2570 | 193 | 125 |
| all_nonempty_descriptions | hybrid | switch | I | hit@1 | -3.3247 | -4.6365 | -2.0372 | 970 | 296 |
| all_nonempty_descriptions | qwen3_1.7b_q8 | repeat | I | hit@1 | 5.0725 | 0.5435 | 10.1449 | 69 | 69 |
| all_nonempty_descriptions | qwen3_1.7b_q8 | switch | I | hit@1 | -0.6757 | -2.9561 | 1.6892 | 148 | 148 |
| contains_null_or_blank_descriptions | bge | repeat | I | hit@1 | 17.6471 | 0.4382 | 36.3175 | 68 | 49 |
| contains_null_or_blank_descriptions | bge | switch | I | hit@1 | -0.0649 | -2.3743 | 2.1641 | 385 | 115 |
| contains_null_or_blank_descriptions | bm25 | repeat | I | hit@1 | 25.3676 | 17.5670 | 32.0315 | 68 | 49 |
| contains_null_or_blank_descriptions | bm25 | switch | I | hit@1 | -2.2727 | -3.9476 | -0.8085 | 385 | 115 |
| contains_null_or_blank_descriptions | hybrid | repeat | I | hit@1 | 18.3824 | 9.7452 | 26.0003 | 68 | 49 |
| contains_null_or_blank_descriptions | hybrid | switch | I | hit@1 | -3.7013 | -5.7854 | -1.7045 | 385 | 115 |
| contains_null_or_blank_descriptions | qwen3_1.7b_q8 | repeat | I | hit@1 | -0.8065 | -10.0806 | 8.4677 | 31 | 31 |
| contains_null_or_blank_descriptions | qwen3_1.7b_q8 | switch | I | hit@1 | -4.0865 | -8.4135 | 0.7212 | 52 | 52 |

上表description_cohort完整名称见audits/description_quality_effects.csv（此表保留在原CSV列中）；all_nonempty_descriptions为全部候选自然语言描述非空的296任务子集，contains_null_or_blank_descriptions为115任务。这里是数据缺陷发现后的客观可用性敏感性，不替换原411主样本、不改原标签或删除不利结果。

## 生成式跨Server分组

| description_cohort | metric | effect | ci_low | ci_high | n | n_tasks |
| --- | --- | --- | --- | --- | --- | --- |
| all_available_fields_mixed | hit@1 | -0.0234 | -0.0547 | 0.0052 | 96 | 96 |
| all_available_fields_mixed | hit@5 | -0.0482 | -0.0807 | -0.0169 | 96 | 96 |
| all_nonempty_descriptions | hit@1 | -0.0018 | -0.0299 | 0.0282 | 71 | 71 |
| all_nonempty_descriptions | hit@5 | -0.0335 | -0.0704 | 0.0018 | 71 | 71 |
| contains_null_or_blank_descriptions | hit@1 | -0.0850 | -0.1550 | -0.0200 | 25 | 25 |
| contains_null_or_blank_descriptions | hit@5 | -0.0900 | -0.1600 | -0.0250 | 25 | 25 |

该表效应为原始比例（乘100为百分点）。完整描述子集的CI跨零不能自动证明缺失描述造成损害，因为任务域、阶段、样本量随子集一起变化。这进一步限制了将生成式探索信号称普遍机制的合理性。主21端点仍基于所有实际可用字段的原始面板；补充分组不构成独立验证。
