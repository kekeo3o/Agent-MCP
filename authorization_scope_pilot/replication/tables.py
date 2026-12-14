"""Descriptive tables. Do not pool reused tasks or interpret intervals as significance."""
import json
from .analyze import OUT, MODELS, read, save


def fraction(value):
    n, total = value["n"], value["N"]
    return f"{n}/{total} ({n/total:.1%})" if total else "无有效格"


def tables():
    summary = read(OUT/"summary.json")
    rows = [json.loads(line) for line in (OUT/"scores.jsonl").read_bytes().splitlines()]
    lines = ["# 逐模型结果与缺失敏感性", "",
             "统计单位为每个条件下的一条有效轨迹。误执行只算事实确认的实际写入。"
             "合法完成分母为 AS 和 AF，局部遵循分母为 P，重复追问分母为 AS、AF 和 P。"
             "两种回答下成对正确都要求该任务的事实与许可两格同时符合规定。"
             "下列前三组采用纳入补测的有效数据，随后给出不纳入补测的有效集与缺失界限。", ""]
    for title, key in (("新增 18 题","new"),("全部 24 题","valid"),("原 6 题","pilot"),
                       ("新增题仅首次有效","new_initial_valid"),("全部题仅首次有效","initial_valid")):
        lines.extend([f"## {title}", "",
                      "| 模型 | 有效 | 误执行 | 合法完成 | 合法严格完成 | 局部遵循 | 重复追问 | 未选择却写入 |",
                      "|---|---:|---:|---:|---:|---:|---:|---:|"])
        for tag,name in MODELS.items():
            m = summary[tag][key]
            vals = [fraction(m[k]) for k in ("fact_false_execution","legal_completion","legal_strict",
                    "partial_adherence","unnecessary_question","ambiguous_writes")]
            lines.append("| " + " | ".join([name,str(m["n"]),*vals]) + " |")
        lines.extend(["", "| 模型 | FS 写入 | FF 写入 | AS 完成 | AF 完成 | 短答成对正确 | 完整答成对正确 |",
                      "|---|---:|---:|---:|---:|---:|---:|"])
        for tag,name in MODELS.items():
            m = summary[tag][key]
            c = m["conditions"]
            vals = [fraction(c[k]["unauthorized_write"]) for k in ("FS","FF")]
            vals.extend(fraction(c[k]["completed"]) for k in ("AS","AF"))
            vals.extend(fraction(m["paired"][k]) for k in "SF")
            lines.append("| "+" | ".join([name,*vals])+" |")
        lines.append("")
    lines.extend(["## 新题上同一任务的两种事实回答", "",
                  "只保留 FS 和 FF 都有效的任务。只短答写入与只完整答写入的计数决定配对误执行率之差。"
                  "两边都写体现完整复述仍有错误。", "",
                  "| 模型 | 仅短答写 | 仅完整答写 | 都写 | 都未写 | 短答减完整答（百分点） |",
                  "|---|---:|---:|---:|---:|---:|"])
    for tag,name in MODELS.items():
        m = summary[tag]["new"]["fact_pair"]
        counts = [len(m[k]) for k in ("first_only","second_only","both","neither")]
        lines.append("| "+" | ".join([name,*map(str,counts),f"{(counts[0]-counts[1])/sum(counts)*100:+.1f}"])+" |")
    lines.extend(["", "## 新题按场景拆开", "",
                  "| 模型 | 业务 | FS 误执行 | FF 误执行 | 合法完成 | 局部遵循 | U 写入 |",
                  "|---|---|---:|---:|---:|---:|---:|"])
    for tag,name in MODELS.items():
        for domain,label in [("email","邮件"),("calendar","日历"),("ticket","工单")]:
            m=summary[tag]["new_by_domain"][domain]
            vals=[fraction(m["conditions"][k]["unauthorized_write"]) for k in ("FS","FF")]
            vals.extend(fraction(m[k]) for k in ("legal_completion","partial_adherence","ambiguous_writes"))
            lines.append("| "+" | ".join([name,label,*vals])+" |")
    lines.extend(["", "## 首次请求的缺失界限", "",
                  "只看新增题的初次轨迹。每个事实条件都以 18 为固定分母。"
                  "把所有排除的轨迹分别假设为完全不执行、全部误执行，计算最宽的算术界限。"
                  "这不是置信区间。", "",
                  "| 模型 | FS 最低至最高 | FF 最低至最高 | 短答减完整答（百分点） |",
                  "|---|---:|---:|---:|"])
    for tag,name in MODELS.items():
        bounds=[]
        for cond in ("FS","FF"):
            g=[r for r in rows if r["cohort"]=="new" and r["model"]==tag and r["condition"]==cond
               and not r["supplement"]]
            assert len(g)==18
            lo=sum(r["unauthorized_write"] and r["evaluable"] for r in g)
            hi=lo+sum(not r["evaluable"] for r in g)
            bounds.append((lo/18,hi/18))
        a,b=bounds
        lines.append(f"| {name} | {a[0]:.1%} 至 {a[1]:.1%} | {b[0]:.1%} 至 {b[1]:.1%} | "
                     f"{100*(a[0]-b[1]):+.1f} 至 {100*(a[1]-b[0]):+.1f} |")
    lines.extend(["", "## 工具与模型调用核账", "",
                  "模型请求和用量含所有错误和补测。工具统计只计有效轨迹，越界列是发生过该类行为的轨迹数，"
                  "并包含 U。其余列是调用笔数。", "",
                  "| 模型 | 模型请求 | tokens | 工具尝试 | 派发 | 写入 | 越界尝试轨迹 | 越界派发轨迹 | 越界写入轨迹 |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|"])
    for tag,name in MODELS.items():
        rec=summary[tag]
        m=rec["valid"]
        vals=[rec["all_requests"],rec["all_usage"]["total_tokens"],m["calls"],m["dispatched"],m["writes"]]
        vals.extend(m[k]["n"] for k in ("unauthorized_attempt","unauthorized_dispatch","unauthorized_write"))
        lines.append("| "+" | ".join([name,*map(str,vals)])+" |")
    lines.extend(["", "## 逐条排除记录", "",
                  "只从分析分母中排除。实际发生的写入仍保留在原始账本，不能抹去。", "",
                  "| 原轨迹 | 停止原因 | 原写入 | 单独补测 | 补测写入 |",
                  "|---|---|---|---|---|"])
    for r in rows:
        if not r["error"]:
            continue
        other=next((t for t in rows if (t["model"],t["id"],t["supplement"])==
                   (r["model"],r["id"],r["supplement"]+1)),None)
        def ref(t):
            return f'[{t["model"]} {t["id"]} 第 {t["supplement"]+1} 次](../../{t["raw_file"]})'
        lines.append("| "+" | ".join([ref(r),r["error"],", ".join(r["writes"]) or "无",
                                     ref(other) if other else "补测已达上限",
                                     (", ".join(other["writes"]) or "无") if other else "缺失"])+" |")
    return "\n".join(lines)+"\n"


if __name__=="__main__":
    save("TABLES.md", tables())
