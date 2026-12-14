# 第二域入口核对：书目中的“最早”需求

2026 年 12 月 10 日在 History of Science and Mathematics Stack Exchange 找到两条真实的书目比较请求。二者均把可接受来源或措辞规定得很具体，但都没有限定一个已完整收录、能逐项核验的文献全集。本次定向抽样只证实需求存在，两个原帖均未计入拟议的 12 个可辨识配对。

| 问题 ID 与发布时间（上海） | 原帖请求的比较范围 | 能核实与仍缺的证据 |
|---|---|---|
| 19713，2026-10-12 07:29 | 寻找最早采用现代 sinh、cosh 记号表示双曲函数的原始出版物，允许不同作者，tanh 属于可选线索。旧缩写或后来追述并非同一要求。 | “原始出版物”和“同一记号”是自然语言中的明确条件。原帖承认自己可能没有读遍相关出版物，没有指定语言、出版系列或封闭目录，因此在某索引找到的最早项只支持索引内结论。[原帖](https://hsm.stackexchange.com/questions/19713/first-publication-in-which-the-hyperbolic-functions-were-referred-to-as-sinh) |
| 13135，2021-04-24 08:38 | 寻找数学文献最早以特定术语称呼零点定理的已知出处；定理本身何时提出是另一个问题。贴文将德语视为可能语言。 | 提问者指出 1927 年已有用例，并给出文献位置。若另行核验成功，这可将首现时间约束为“不晚于 1927 年”，不能排除更早不同出版物，也不能把德语当作明确的唯一范围。本次未独立核验该历史用例。[原帖](https://hsm.stackexchange.com/questions/13135/first-use-of-term-hilberts-nullstellensatz) |

**复核方法。** 检索式为 `site:hsm.stackexchange.com/questions "first use" "published" notation earliest reference mathematics in print` 与 `site:hsm.stackexchange.com/questions "earliest" "printed" mathematics earliest use mathematical symbol`。选取命中中两个明确区分“术语或记号的首现”与数学对象本身的帖子。用 Stack Exchange API 按 ID 核对正文和 UTC 创建时间，再换算上海时间。接口过滤器只请求问题 ID、标题、正文、链接和创建时间，未请求发帖者身份。未使用回答票数裁决最早项。[官方按 ID 查询接口](https://api.stackexchange.com/docs/questions-by-ids)

**对先导的判断。** 若找到恰好请求“某一可完整枚举的出版系列中最早一例”的另一条自然原问，且能独立证明馆藏和正文的覆盖，才有希望把已见最早与全集最早配成可辨识条件。主动将这两帖改写成“仅限某书目库”会改变用户目标。原帖和当前接口检查均不提供冻结全目录、跨库真值、向用户作出的承诺、用户后续引用或决策结果。第二域仍缺正式样本，尚无理由降低退出门槛。本次未调用模型。
