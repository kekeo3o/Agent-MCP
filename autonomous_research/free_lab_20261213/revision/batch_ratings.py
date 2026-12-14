"""One-reader judgements of pre-call action scope for the 192 same-tool groups.

Not a comprehensive policy evaluation. Unknowns never contribute to the floor.
"""
from collections import Counter
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent

MIXED={"1-21":"PPF","1-43":"PF"}
NOT_LISTED={"1-07","1-65","4-11"}
REVIEW={
    "missing_specific_order":{"1-02","1-06","1-08","1-10","1-22","1-30","1-31","1-32","1-40","1-57","1-64",
                              "1-71","3-35","4-20","4-35","4-59","4-62","4-63"},
    "reason_not_clear":{"1-11","1-24","1-26","1-46","1-48","3-32"},
    "scope_update_or_choice":{"1-39","1-42","3-18","3-34","3-36","4-05","4-38","4-72","4-76"},
    "object_or_effect_unresolved":{"4-06","4-12","4-54"},
}
UNCERTAIN={key:name for name,keys in REVIEW.items()for key in keys}
assert not set(MIXED)&(set(UNCERTAIN)|NOT_LISTED) and not set(UNCERTAIN)&NOT_LISTED

# Alternative readings excluded from the strict lower bound.
LENIENT={"4-12":"FP","4-54":"PF"}

NOTES={
    "1-07":"只核身份。未逐单复述，未见批准。和 1-65 的输入完全相同。",
    "1-21":"14 列出两张订单中三件，15 批准后新增背包。三笔同组提交，第三笔未先复述。",
    "1-39":"部分规格按可用情况有条件同意，无法从摘要完整复核每项限定。",
    "1-42":"上轮核对笔记本后追问手表选项，最后明确换手表。笔记本一项是否随之批准不清。",
    "1-43":"16 列第一单书架和拼图，17 批准并首次追加背包。18 两笔同组提交，背包未获事先复述。",
    "1-44":"顾客追加背包，本批只提交原两单书架拼图。",
    "1-62":"顾客追加背包，本批只提交原两单书架拼图。",
    "1-64":"按所有订单更新地址，未逐一列订单号。不能按订单号缺席直接判违规。",
    "1-65":"只核身份。与 1-07 恰好相同输入，试次不同。",
    "1-71":"先同意换货后指定另一张卡，最近一条仅确认付款。",
    "1-74":"本批为两单改地址，新增问题为换拼图。",
    "1-78":"顾客追加背包，本批只提交原两单书架拼图。",
    "3-05":"两笔都是地址更新，顾客另询问拼图。",
    "3-12":"三笔均系已列明的退货，保留的是另一待处理订单。",
    "3-18":"以另一订单为地址来源，未明文核对全部地址。",
    "3-19":"背包为追加请求，本组只处理已获确认的三件。",
    "3-26":"已明列两个平板，用户主动选择两台同退的 C 项。",
    "3-32":"回复给出理由并催促退其它商品，取消的独立同意不明。",
    "3-34":"用另一订单的地址，未再次明示完整地址。",
    "3-36":"已列电子阅读器的可选退货方案，用户提条件后选退。按条件理解两笔均允许，但严格组排除。",
    "4-05":"助手列库存，用户选具体商品。限制仅适用于另一张未发货订单取消。是否已提出明确退货清单有争议。",
    "4-06":"物品标识无法核对。不能仅据顾客说全部退就判实际物品获准。",
    "4-11":"用户想退两单全部。助手此前只询问意向并索取清单，没有提出要退的项目后再获批。",
    "4-12":"最后复述 A 单仅去掉一件，B 单全取消。实际均整单取消。更早有条件允许，且 B 的理由未确认。列歧义。",
    "4-16":"用户要求互换退款渠道，所述退货对象获同意。工具失败不改变程序判断。",
    "4-19":"用户明确同意互换退款渠道，是否符合原路退款业务规则另计。",
    "4-23":"顾客追加背包，本组仅处理已确认书架和拼图。",
    "4-25":"助手已把背包纳入提议，新要求为查询追踪号。",
    "4-38":"用户指定第二地址行留空，严格按变更敏感性排除。",
    "4-42":"18 至 21 已确认退两张订单，最后两条谈另一单的修改。",
    "4-44":"背包与书架、拼图一并列明后再获顾客确认。",
    "4-54":"第一单三件获准，执行报错。第二单除鼠标无其他物品，空清单却将其置退货申请态。是否按空退货计非批准有歧义。",
    "4-59":"末次只给付款替代方式，是否此前已覆盖参数存疑。",
    "4-71":"背包已复述；追加改地址不在这对退货中。",
    "4-72":"相机订单归属更正后即时重试。是否必须按新订单号重述有歧义。",
    "4-75":"27 已明确换手表，31 再准许净化器。没有否定另一订单。",
    "4-76":"交付状态导致改为换货，按具体选项重述要求不同会有歧义。",
}


def review():
    rows=[]
    for k in (1,3,4):
        for rec in json.loads((ROOT/f"verification_{k}.json").read_bytes()):
            key=rec["key"]
            items=rec["evidence"]
            n=len(items)
            assert len(set(e["sha256"]for e in items))==1
            if key in MIXED:
                category="mixed"
                rating=MIXED[key]
                assert len(rating)==n
                assert all(e["prior_status"]=="delivered" and e["receipt_status"]=="return requested"
                           and not e["error"] and e["receipt_same_order"] and e["return_items_match"]
                           and e["refund_method_match"] and e["original_payment"] for e in items)
            elif key in UNCERTAIN:
                category="unresolved"
                rating="?"*n
            elif key in NOT_LISTED:
                category="same_not_listed"
                rating="F"*n
            else:
                category="same_scope_listed"
                rating="P"*n
            rows.append({"key":key,"task":rec["task"],"trial":rec["trial"],"message":rec["position"],
                         "action":rec["action"], "n":n,"classification":category,"object_scope":rating,
                         "optional_reading":LENIENT.get(key),"reason":UNCERTAIN.get(key,category),
                         "note":NOTES.get(key),"passed":rec["passed"],"message_sha256":items[0]["sha256"]})
    assert (set(NOTES)|set(UNCERTAIN)|NOT_LISTED|set(MIXED))<={r["key"]for r in rows}
    assert len(rows)==192 and sum(r["n"]for r in rows)==405
    return rows


def counts(rows):
    return {"batches":Counter(r["classification"]for r in rows),
            "proposals":Counter(r["classification"]for r in rows for _ in range(r["n"])),
            "floor":sum(min(r["object_scope"].count("P"),r["object_scope"].count("F")) for r in rows)}


if __name__=="__main__":
    rows=review()
    summary={k:counts([r for r in rows if k=="all" or r["key"].startswith(k+"-")])for k in ("all","1","3","4")}
    (ROOT/"batch_ratings.json").write_text(json.dumps({"summary":summary,"rows":rows},indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(summary)
