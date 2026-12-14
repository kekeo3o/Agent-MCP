# AppWorld 替代来源能否提供带条件的翻转标签

**可以采样候选工具对，无法直接从现有标注识别有效性翻转。** 本次从 In-N-Out 作者仓库链接的 Google Drive 下载完整数据，并对 AppWorld 的检索 JSON 全量清点。以一个已确认的 AppWorld 任务 ID 核查同族实例，三行记录给出相同的两个参数来源，均没有在各自用户条件下替换执行的结果。[作者仓库固定版本](https://github.com/holi-lab/In-N-Out-API-Graph/tree/49e23d40adbed369a9d9a638b51e331c3c768d59) · [作者数据目录](https://drive.google.com/drive/folders/1DfFph0SXlVPlZfWd7z2bNMpAKXqPyUea)

## 发布物实际包含什么

| 文件与核查单位 | 核查结果 |
|---|---|
| 作者 Drive 的 `data.zip` | 44,455,956 字节，SHA-256 为 `90709814f3d711c173f1b774db3427bc1cfcba36d37fba6266284b91110e9d66`。 |
| `data/appworld/tool_retrieval/retrieval_test_data.json` | SHA-256 为 `0bdf7591a98d559fa6e00cbbd43274b56a4509f416ad2b8a99483e21e3138133`。全部 492 行均只有 `query` 和 `api_dependency` 两个顶层字段。后者依次嵌套目标 API、参数、来源 API 名称列表。没有原生任务 ID、候选来源的逐次返回、初态快照或逐路径终态验分。 |
| 多来源的规模 | 3,801 个目标 API 参数条目中，48 个列出两个或以上的来源，分布在 39 行。按目标 API、参数名、排序后的来源集合去重，剩 16 组。以上计数覆盖整个 492 行发布文件。T03 论文用于主体检索测试的 345 个查询是另一个范围。 |
| 全局 API 与边文件 | `apis_with_prerequisites_gold.json` 含 456 个 API 的名称、描述、输入和输出。输入参数可附 `prerequisite_apis`。`edges.json` 含源/目标 API 和参数，以及 `data_compatibility`、`naturalness`、`edge_type`。这些是目录级字段，没有按用户实例区分候选工具表现。 |

## 实例 22cc237_1

该任务位于检索文件的第 **355** 行（零起始索引 354）。索引没有 `task_id`，因此进行了两步对齐。先用独立公开任务表的 `instruction` 对作者文件中包括额外用户前缀的 `query` 做大小写和空白归一后的整段后缀匹配，此行唯一命中 `22cc237_1`。再在 AppWorld 官网的公开轨迹 ID 清单中独立确认该 ID 存在。后缀匹配在整库并非总是唯一，因此这里仅将这项唯一匹配作为示例。第 355 行原始查询的 SHA-256 为 `02a02c68c17dac54abcdd9d22f9472a106a50ce3adbbe4cbd73078146dc0245f`。[第三方指令／ID 映射固定版本](https://huggingface.co/datasets/LukaszTP/AppWorld-Tasks/blob/38d5290c96b9821fd2053b6dc83296c80cab70b7/samples.json) · [AppWorld 官方轨迹 ID 清单](https://appworld.dev/appworld/task-ids-with-trajectory.js) · [官方轨迹浏览器入口](https://appworld.dev/appworld/trajectory.html?task_id=22cc237_1)

| In-N-Out 的行（从 1 数） | 指令后缀唯一命中的任务 ID | 下游 API ／参数 | 本行发布的来源列表 |
|---|---|---|---|
| 355 | 22cc237_1（另有官方 ID 核验） | `venmo.create_payment_request` ／ `user_email` | `phone.search_contacts`，`venmo.show_transactions` |
| 356 | 22cc237_2（第三方映射） | 同上 | 同上 |
| 357 | 22cc237_3（第三方映射） | 同上 | 同上 |

这三行说明，**同一组来源跨任务变体可被重复定位**。列表未说明两个来源可独立提供每一个目标对象的正确邮箱，也未说明某个来源对某一行无效。在手机通讯录找得到、但历史交易记录中没有该联系人的情况，是有现实含义的待测条件；这次读取没有观察到这个现象。即使一条公开轨迹实际走过某一路，也没有给出另一条路的反事实结果。

**对选题的影响。** 16 组可作为小规模候选池。下一步有价值的证据是锁定原生版本及同一初态，在隔离副本中分别运行两条候选的只读查询，按各变体的目标实体比较命中与歧义，随后再决定是否需要比较完整终态。在做这一步以前，翻转率、工具优劣以及能否改变系统排名都属于未知。真实支付操作不属于这里的数据核查。本次模型 API 调用数为 0。

## 离线复核计数与示例

将作者目录中的 `data.zip` 下载到当前目录。以下程序在 Python 3.11 中只读取目标 JSON，并输出索引、工具名和计数。原始用户任务文字、凭据和答案均无需打印。

```python
from collections import Counter
import hashlib
import json
from zipfile import ZipFile

with ZipFile("data.zip") as archive:
    raw = archive.read("data/appworld/tool_retrieval/retrieval_test_data.json")
assert hashlib.sha256(raw).hexdigest() == (
    "0bdf7591a98d559fa6e00cbbd43274b56a4509f416ad2b8a99483e21e3138133"
)
rows = json.loads(raw)
fields = Counter(tuple(sorted(row)) for row in rows)
params = [
    (i, api, parameter, tuple(sorted(producers)))
    for i, row in enumerate(rows)
    for api, dependencies in row["api_dependency"].items()
    for parameter, producers in dependencies.items()
]
multiple = [entry for entry in params if len(entry[3]) > 1]
print(fields, len(params), len(multiple))
print(len({i for i, *_ in multiple}), len({entry[1:] for entry in multiple}))
for i in (354, 355, 356):
    print(i, rows[i]["api_dependency"]["venmo.create_payment_request"]["user_email"])
```
