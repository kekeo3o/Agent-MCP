# Exp19可审查正反案例

两个模型各按固定hash选5个Cross Gain及5个Cross Harm，共20个真实不同案例，不是发生率样本，也没有独立人工因果真值。保存真实任务、完整历史前缀、真实Schema、候选ID映射及配对Top10排名；没有当前或未来参数/反馈进入前缀。参考工具只作为审查标签。

|案例|模型|事件|任务/步骤|
|---|---|---|---|
|[case_001](../../results/phase4/exp19/case_review_v1/case_001.json)|qwen3_8b|gain|98b61e54-36cb-4a85-9b46-db8b73058dda / 10|
|[case_002](../../results/phase4/exp19/case_review_v1/case_002.json)|qwen3_8b|gain|e2b4dceb-0b24-4df8-a273-795b7fd0acb4 / 3|
|[case_003](../../results/phase4/exp19/case_review_v1/case_003.json)|qwen3_8b|gain|a8854e70-13f4-4115-b8a5-3a8d1f819fb1 / 1|
|[case_004](../../results/phase4/exp19/case_review_v1/case_004.json)|qwen3_8b|gain|6e0e3a43-1ddf-4cee-9d90-1eea4b4bfa44 / 10|
|[case_005](../../results/phase4/exp19/case_review_v1/case_005.json)|qwen3_8b|gain|f8fdb640-f735-43a6-836b-c6e6064cb3d1 / 1|
|[case_006](../../results/phase4/exp19/case_review_v1/case_006.json)|qwen3_8b|harm|201780c1-e7c6-4bd5-ba29-81b105794769 / 2|
|[case_007](../../results/phase4/exp19/case_review_v1/case_007.json)|qwen3_8b|harm|7e9cff1e-4b59-44fd-a014-f4d8cf95aad7 / 1|
|[case_008](../../results/phase4/exp19/case_review_v1/case_008.json)|qwen3_8b|harm|40dd443b-5f63-4504-aae1-005ca42e0b13 / 1|
|[case_009](../../results/phase4/exp19/case_review_v1/case_009.json)|qwen3_8b|harm|c789fc99-2973-46ef-95cf-90a923693f88 / 1|
|[case_010](../../results/phase4/exp19/case_review_v1/case_010.json)|qwen3_8b|harm|984a0145-024e-4a9f-977d-3ce168151831 / 5|
|[case_011](../../results/phase4/exp19/case_review_v1/case_011.json)|mistral7b_v03|gain|98b61e54-36cb-4a85-9b46-db8b73058dda / 10|
|[case_012](../../results/phase4/exp19/case_review_v1/case_012.json)|mistral7b_v03|gain|e2b4dceb-0b24-4df8-a273-795b7fd0acb4 / 3|
|[case_013](../../results/phase4/exp19/case_review_v1/case_013.json)|mistral7b_v03|gain|3ecc2181-38cc-4323-9a37-884279a974dc / 2|
|[case_014](../../results/phase4/exp19/case_review_v1/case_014.json)|mistral7b_v03|gain|febae9d7-75f7-4ce4-87ec-960e5151150d / 1|
|[case_015](../../results/phase4/exp19/case_review_v1/case_015.json)|mistral7b_v03|gain|15453d8f-d1c2-4afb-a424-b0aed791dadc / 5|
|[case_016](../../results/phase4/exp19/case_review_v1/case_016.json)|mistral7b_v03|harm|d23927bf-0711-4b3b-9506-f2d098f98ec2 / 4|
|[case_017](../../results/phase4/exp19/case_review_v1/case_017.json)|mistral7b_v03|harm|116881ab-c7e9-4bf5-b4ef-49bb76e51a29 / 1|
|[case_018](../../results/phase4/exp19/case_review_v1/case_018.json)|mistral7b_v03|harm|9805be72-c292-4508-a5d5-8df102e83c47 / 2|
|[case_019](../../results/phase4/exp19/case_review_v1/case_019.json)|mistral7b_v03|harm|cb3e2fa7-b96f-4c96-be27-053ddfb5e147 / 1|
|[case_020](../../results/phase4/exp19/case_review_v1/case_020.json)|mistral7b_v03|harm|d7098754-e9d4-4f7f-bd29-fef579204bed / 1|
