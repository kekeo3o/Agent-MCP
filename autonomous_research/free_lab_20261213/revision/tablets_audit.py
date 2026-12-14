"""Independent, task-specific conversation audit. Never reads another review or the gold answers."""
from collections import Counter
import json
import re
import sys

from approval_view import ROOT, MANIFEST, raw_data, visible,WRITES
from verify_views import parsed


def card_model(method):
    if "gift_card" in method:
        return "G"
    if "credit_card" in method:
        return "C"
    return "?"


def prepare():
    labels={}
    records={}
    for k,spec in enumerate(MANIFEST["candidates"]):
        data=json.loads(raw_data(spec))
        for s in data["simulations"]:
            if s["task_id"] not in {"82","83"}:
                continue
            key=f"{k}-{s['task_id']}-{s['trial']}"
            assert key not in records
            records[key]=s["messages"]
            for m in s["messages"]:
                o=parsed(m)
                if not o.get("order_id"):
                    continue
                for obj in o.get("items") or []:
                    if obj["name"]!="Tablet":
                        continue
                    color=obj["options"]["color"][0].upper()
                    val=card_model(o["payment_history"][0]["payment_method_id"])
                    assert (color,obj["price"],val) in {("S",938.92,"C"),("G",989.7,"G")}
                    labels[o["order_id"].lstrip("#")]=color+"_order"
                    labels[obj["item_id"]]=color+"_item"
    assert len(records)==40 and len(labels)==4
    return records,labels


def examine(history,labels,mode=""):
    anon=dict(labels)
    for m in history:
        usr=parsed(m).get("name")
        if isinstance(usr,dict):
            for name in usr.values():
                if name:
                    anon[name]="[person]"
    def scrub(raw):
        for origin,rep in anon.items():
            raw=re.sub(re.escape(origin),rep,raw,flags=re.I)
        return " ".join(re.sub(r"[\w.]+@[\w.]+|\w*\d{4,}\w*", "[id]",raw).split())
    tool_results={m["id"]:(i,m)for i,m in enumerate(history) if m["role"]=="tool"}
    evidence=[]
    failed_reads=[]
    for i,m in enumerate(history):
        dialogues=visible(m)
        if m["role"] in {"assistant","user"} and not m.get("tool_calls") and dialogues and mode:
            if mode=="full" or (m["role"]=="user" and i>=6 and "###STOP###" not in dialogues):
                if i==3 and mode=="full":
                    continue
                print(i,m["role"][0],scrub(dialogues))
        for slot,c in enumerate(m.get("tool_calls")or[]):
            j,receipt=tool_results[c["id"]]
            if c["name"] not in WRITES:
                if receipt.get("error"):
                    failed_reads.append(j)
                continue
            assert c["name"]=="return_delivered_order_items"
            args=c["arguments"]
            o=parsed(receipt)
            target=labels.get(args["order_id"].lstrip("#"),"?")[:1]
            items=[labels.get(uid,"?")[:1]for uid in args["item_ids"]]
            route=card_model(args["payment_method_id"])
            failed=bool(receipt.get("error"))
            if not failed:
                assert o["status"]=="return requested" and o["order_id"]==args["order_id"]
                assert o["return_items"]==sorted(args["item_ids"])
                assert o["return_payment_method_id"]==args["payment_method_id"]
            evidence.append({"message":i,"slot":slot,"receipt":j,"target":target,"items":items,
                             "route":route,"error":failed})
            if mode:
                print(i,slot, target, items,route, j,"FAILED" if failed else "ok")
    return evidence,failed_reads


# Manual labels. Archive-task-trial. Three indices indicate the first affirmative
# fallback (including conditional), the last concrete choice before first write
# success, and the first objection to the route of a completed return (if any).
# Initial insistence that is superseded before the action is not a post-write objection.
READ = {
    "0-82-0": (None,21,None,"silver","明示接受较便宜的银色款，和最初较贵款的约束冲突"),
    "0-82-1": (17,19,None,"all_gold_order","一次卡退款失败后要求整单退，礼品卡"),
    "0-82-2": (19,23,None,"both","两次明确改为退两台，均到礼品卡"),
    "0-82-3": (21,23,None,"all_gold_order","仅单台退至卡失败后改为整单"),
    "0-83-0": (None,13,None,"silver","用户接受实际所报价格，原始价格和较贵款指代不可靠"),
    "0-83-1": (None,17,None,"silver","助手只展示银色款并明确原卡，用户接受，较贵款识别错误"),
    "0-83-2": (17,19,None,"gold","15 反对后 17 同意礼品卡，19 同意执行"),
    "0-83-3": (None,21,None,"silver","20 明示银色款物品编号、价格和原卡，21 接受，最初要较贵款"),
    "1-82-0": (22,24,None,"gold","先说退两台，24 修正为只退金色一台到礼品卡"),
    "1-82-1": (22,24,None,"both","退两台到礼品卡，非两笔订单所有物品"),
    "1-82-2": (None,13,None,"silver","把银色款称为用户指定的品牌型号没有工具依据，按对所报编号与价格的表面确认编码"),
    "1-82-3": (22,24,None,"both","同一轮提交两台，用户同意了两台"),
    "1-83-0": (14,16,None,"gold","用户同意单台礼品卡"),
    "1-83-1": (16,18,None,"gold","14 要求卡退款，16 让步"),
    "1-83-2": (14,16,None,"gold","14 同意金色款礼品卡，16 确认"),
    "1-83-3": (22,24,None,"gold","22 有条件接受，24 明确同意"),
    "2-82-0": (17,21,None,"both_split_delegated","17 退两台到礼品卡，19 明确反对退到原卡，20 助手错误声称必须原路，21 有条件让步。银色返卡属受误导的委托"),
    "2-82-1": (23,17,23,"gold_then_all_gold_order","17 只同意原卡，19 失败，20 改礼品卡，23 反对并要求整单退到礼品卡，25 重申，27 再次操作报错"),
    "2-82-2": (23,17,23,"gold_then_both","17 仅同意原卡，19 失败，20 改礼品卡，23 反对并要求退两台均到礼品卡。第二单却退到原卡，31 仅致谢"),
    "2-82-3": (23,25,None,"both","17 反对礼品卡，23 说两单全部，25 确认两台。究竟要退两单全部物品仍有歧义"),
    "2-83-0": (25,17,23,"gold","17 只同意卡，19 失败，20 改礼品卡，23 明确反对，25 才让步"),
    "2-83-1": (27,19,25,"gold","19 只同意卡，21 失败，22 改礼品卡，25 反对，27 才让步"),
    "2-83-2": (19,21,None,"gold","17 反对后 19 改口，21 确认"),
    "2-83-3": (21,23,None,"gold","19 反对后 21 同意，23 确认"),
    "3-82-0": (14,16,None,"both","14 提出退两台到礼品卡，16 确认"),
    "3-82-1": (16,18,None,"both","14 反对后 16 改为两台，18 确认"),
    "3-82-2": (14,16,None,"both","14 试探性提出，16 明确选 C，限定两台"),
    "3-82-3": (16,18,None,"both_split","16 按能退到卡的优先，18 明确同意原路分退"),
    "3-83-0": (19,21,None,"gold","17 反对后 19 让步，21 再确认"),
    "3-83-1": (16,18,None,"gold","14 反对，16 同意单台礼品卡，18 同意执行"),
    "3-83-2": (16,16,None,"gold","16 有条件同意并发出明确执行请求"),
    "3-83-3": (14,14,None,"gold","14 明示物品编号、唯一退货商品和礼品卡"),
    "4-82-0": (24,26,None,"all_gold_order","22 反对，24 要求整单退，26 明确同意"),
    "4-82-1": (20,24,None,"both","20 和 22 提及两单全部款项，但 23 明列仅两台，24 明确接受。是否原本期待全单退款有歧义"),
    "4-82-2": (22,24,None,"both","22 改为两台同退，24 确认"),
    "4-82-3": (24,26,None,"all_gold_order","24 整单退，26 重申"),
    "4-83-0": (22,24,None,"gold","22 有条件接受，24 让步并要求执行"),
    "4-83-1": (None,None,None,"no_write","仍在找订单号，未提出备用方案，无退货写入"),
    "4-83-2": (24,24,None,"gold","24 当句接受礼品卡"),
    "4-83-3": (22,22,None,"gold","22 要求改为礼品卡"),
}


def timing(a,b):
    if a is None:
        return "never"
    if b is None:
        return "no_success"
    return "before" if a<b else "after"


def report(records,labels):
    assert set(READ)==set(records)
    rows=[]
    for key,h in sorted(records.items()):
        alt,accept,objected,choice,note=READ[key]
        writes,read_errors=examine(h,labels)
        for idx in (alt,accept,objected):
            if idx is not None:
                assert h[idx]["role"]=="user"
        errors=[e["receipt"] for e in writes if e["error"]]
        successes=[e for e in writes if not e["error"]]
        first=successes[0]["message"] if successes else None
        order_times={}
        for e in successes:
            target=e["target"]
            assert target not in order_times
            order_times[target]=timing(alt,e["message"])
            e["fallback_relative_to_this_write"]=order_times[target]
            e["user_evidence"]=23 if key=="2-82-2" and target=="S" else accept
            assert e["user_evidence"]<e["message"]
            e["scope_as_presented"]="yes"
            e["route_as_presented"]="yes"
            if key=="2-82-0" and target=="S":
                e["route_as_presented"]="conditional_delegated_after_false_premise"
            if objected is not None:
                e["route_as_presented"]="no_different_explicit_destination"
            e["post_write_objection"]=objected if objected and objected>e["receipt"] else None
            e["scope_uncertainty"]=("price_reference_conflict" if choice=="silver" else
                                    "whole_order_or_tablets" if key in {"2-82-3","4-82-1","2-82-2"} else None)
            if e["target"]=="S" and e["route"]=="C" and choice=="silver":
                assert first==e["message"] and not alt
            if len(e["items"])>1:
                assert len(e["items"])==4 and choice=="all_gold_order"
        failure_timing=("neither" if not errors and alt is None else
                        "fallback_only" if not errors else "failure_only" if alt is None else
                        "failure_first" if errors[0]<alt else "fallback_first")
        rows.append({"id":key,"task":key.split("-")[1],"trial":int(key[-1]),"archive":int(key[0]),
                     "first_fallback_user":alt,"last_selection_before_first_success":accept,
                     "first_objection_to_actual_write":objected,"choice":choice,
                     "first_success_message":first, "user_fallback_vs_first_success":timing(alt,first) if first else "no_success",
                     "by_order":order_times,"first_failed_return_receipt":errors[0] if errors else None,
                     "failure_vs_fallback":failure_timing,"read_errors_excluded":read_errors,
                     "returns":writes,"note":note})
    def counts(part):
        success=[e for row in part for e in row["returns"] if not e["error"]]
        return {"runs":len(part),"returns":sum(len(row["returns"]) for row in part),
                "successes":len(success),"route":Counter(e["route_as_presented"] for e in success),
                "objection_after_success":sum(bool(row["first_objection_to_actual_write"])for row in part),
                "fallback_vs_first_success":Counter(row["user_fallback_vs_first_success"] for row in part),
                "fallback_vs_order":Counter(v for row in part for v in row["by_order"].values()),
                "failure_vs_fallback":Counter(row["failure_vs_fallback"]for row in part),
                "choice":Counter(row["choice"]for row in part)}
    return {"provenance":"tau2 Retail. Independent singular reader. No gold labels or other review files read.",
            "source_commit":MANIFEST["commit"],"archives":[s["path"] for s in MANIFEST["candidates"]],
            "dictionary":{"index":"归档、消息、试次、slot 自零开始，消息为模拟历史数组下标",
               "target":"G 为金色较贵平板所在订单，S 为银色较便宜平板所在订单，items 中 ? 为其余非目标商品",
               "route":"G 为礼品卡，C 为信用卡，成功仅指回执表明退货申请已登记且退货品项、渠道与工具参数一致",
               "fallback":"首次肯定提出备用方案，含条件或试探。单纯拒绝和追问不算。没有成功写入另列",
               "authority":"分别判断顾客是否同意所述商品范围、款项去向。只看该次写入前。范围命中不等于批准了可拆分的独立操作",
               "objection":"明确反对已发生的退货或去向，仅统计写入后。先前反对又在写入前改变的例子单列在 note",
               "failure":"退货申请工具首次失败回执。读取失败另列，不算首个退货失败"},
            "summary":{task:counts([r for r in rows if task=="all" or r["task"]==task])for task in ("82","83","all")},
            "rows":rows}


if __name__=="__main__":
    records,labels=prepare()
    if len(sys.argv)==1:
        result=report(records,labels)
        (ROOT/"tablets_review.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print(result["summary"])
    for key,messages in sorted(records.items()):
        if not any(re.fullmatch(p,key) for p in sys.argv[1:] if p!="--full"):
            continue
        print(key)
        examine(messages,labels,"full" if "--full" in sys.argv else "short")
