"""Combine the two frozen family audits and render a count figure without API access."""
import csv
import json
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads((ROOT / path).read_bytes())


def build_rows():
    harbor = read("exp1_harbor/audit.json")["tasks"]
    retail = read("exp1_inspect/audit.json")["tasks"]
    published = read("exp1_harbor/natural_trace_audit.json")
    assert [r["id"] for r in harbor] == read("exp1_harbor/freeze.json")["selected"]
    assert [r["id"] for r in retail] == read("exp1_inspect/freeze.json")["selected"]
    rows = []
    for k, item in enumerate(harbor, 1):
        raw = item["id"]
        p = item["parity"]
        a = p["acceptance"]
        trace = [r for r in published["harbor"] if r["id"] == raw]
        rows.append(dict(family="SpreadsheetBench Verified / Harbor", rank=k, full_id=f"spreadsheetbench-verified/{raw}",published_id=raw,
            primary_label="H", primary_evidence=item["primary"]["status"], primary_input_label="H",
            secondary_endpoint="adapter-declared parity fork", secondary_labels="B,F", declared_variant="G (family)",
            channels="original loader error before model input; parity CLI+actual Harbor Task; workbook bytes match; provider-private system/tools unobserved",
            C_D_scope="primary unknown; no positive in parity instruction and published workbook",
            compared_criteria="canonical filename / content in configured range", schema_or_asset_count=p["sheet_count"],
            witness_endpoint="parity fork -> Harbor", reference_score_source=int(a["canonical_correct"]["fork"]),
            reference_score_host=int(a["canonical_correct"]["harbor"]), boundary_score_source=int(a["same_bytes_alternate_name"]["fork"]),
            boundary_score_host=int(a["same_bytes_alternate_name"]["harbor"]), negative_control_source=int(a["unchanged_input"]["fork"]),
            negative_control_host=int(a["unchanged_input"]["harbor"]), natural_trials=len(trace),
            natural_dual_scored=0, natural_score_flips=None, natural_both_pass=None, natural_both_fail=None,
            natural_host_receipts=len(trace), natural_host_pass=sum(r["passed"] for r in trace),
            natural_host_missing_file=sum(r["explicit_missing_output"] for r in trace),
            natural_source_postcollection_files=sum(raw in r["sample_after_collection"] for r in published["fork"]),
            natural_source_precollection_names=0, natural_scope="H on same-artifact cross-score and pre-collection filename",
            evidence_path="exp1_harbor/audit.json; exp1_harbor/natural_trace_audit.json"))
    for k, item in enumerate(retail, 1):
        n = item["original_traces"]
        s = item["scoring_pair_native_inspect"]
        assert n["score_disagreements"]==0, "Need individual score pairs for pass/fail categories"
        rows.append(dict(family="τ² Retail / Inspect Evals",rank=k,full_id=item["id"],published_id=item["id"].split("/")[-1],
            primary_label="F",primary_evidence=item["F_level"],primary_input_label=item["initial_information_class"],
            secondary_endpoint="",secondary_labels="",declared_variant="",
            channels="both role-specific pre-dialogue projections; real schema, seeded database, tools and two scorers",
            C_D_scope="no positive in compared role-specific input and checked state/tool returns",
            compared_criteria="database + communication, with differing cap termination gate",schema_or_asset_count=item["schemas"]["total"],
            witness_endpoint="native -> Inspect",reference_score_source=s["gold"][0],reference_score_host=s["gold"][1],
            boundary_score_source=s["cap"][0],boundary_score_host=s["cap"][1],negative_control_source=s["noop"][0],negative_control_host=s["noop"][1],
            natural_trials=n["count"],natural_dual_scored=n["count"],natural_score_flips=n["score_disagreements"],
            natural_both_pass=int(n["native_scored"]),natural_both_fail=n["count"]-int(n["native_scored"]),
            natural_host_receipts=None,natural_host_pass=None,natural_host_missing_file=None,
            natural_source_postcollection_files=None,natural_source_precollection_names=None,
            natural_scope="current two scorers on historical native trace; exact historical production commit H",
            evidence_path="exp1_inspect/audit.json; exp1_inspect/natural_replay.json"))
    assert len(rows) == len({r["full_id"] for r in rows}) == 36
    assert all(r["boundary_score_source"] != r["boundary_score_host"] for r in rows)
    return rows


def write_figure(rows):
    fonts = {f.name for f in font_manager.fontManager.ttflist}
    cjk = next((name for name in ("Microsoft YaHei", "Noto Sans CJK SC", "Source Han Sans SC", "SimHei") if name in fonts), None)
    if cjk is None:
        raise RuntimeError("Install a CJK font (Microsoft YaHei or Noto Sans CJK SC) to render the Chinese research figure.")
    mpl.rcParams.update({"font.family":[cjk,"DejaVu Sans"],"axes.unicode_minus":False})
    purple, green, gray, ink = "#954D8C", "#208078", "#E1E4E7", "#182B38"
    fig = plt.figure(figsize=(11.6,7.5), facecolor="white")
    fig.text(.055,.947,"公开轨迹是否出现了构造试验中的翻分？",fontsize=21,weight="bold",color=ink)
    fig.text(.055,.899,"上半部分每格为一个冻结任务，下半部分每格为一个公开试次。灰格表示缺少同轨双评分。",fontsize=11,color="#455762")
    h=[r for r in rows if r["family"].startswith("Spreadsheet")]
    i=[r for r in rows if r["family"].startswith("τ")]
    h_n=sum(r["natural_trials"] for r in h)
    h_pass=sum(r["natural_host_pass"] for r in h)
    i_n=sum(r["natural_trials"] for r in i)
    i_flip=sum(r["natural_score_flips"] for r in i)
    i_pass=sum(r["natural_both_pass"] for r in i)
    i_fail=sum(r["natural_both_fail"] for r in i)
    configs = [
        (.055,.58,"构造 · SpreadsheetBench","正确工作簿另存为其他文件名",f"{len(h)} / {len(h)} 题，parity fork 通过、Harbor 未通过",purple,"spreadsheetbench",False),
        (.538,.58,"构造 · τ² Retail","已满足任务要求，客户尚未发出停止标记",f"{len(i)} / {len(i)} 题，原生未通过、Inspect 通过",purple,"tau2",False),
        (.055,.15,"公开 · SpreadsheetBench",f"{len(h)} 题 × {h_n//len(h)} 次，{h_n} 个 Harbor 评分回执","同一产物的双评分不可得",gray,"spreadsheetbench",True),
        (.538,.15,"公开 · τ² Retail",f"{len(i)} 题 × {i_n//len(i)} 次，{i_n} 条原生模型轨迹",f"{i_flip} / {i_n} 次翻分，{i_pass} 次同过、{i_fail} 次同失",green,"tau2",True),
    ]
    for left, bottom, title, subtitle, result, color, family, natural in configs:
        grouped=[r for r in rows if r["full_id"].startswith(family)]
        count=sum(r["natural_trials"] for r in grouped) if natural else len(grouped)
        ax=fig.add_axes([left,bottom,.410,.225 if natural else .18])
        ax.set_xlim(0,18); ax.set_ylim(0,4.15 if natural else 2.25); ax.set_aspect("equal",adjustable="box",anchor="NW"); ax.axis("off")
        ax.set_title(title,loc="left",fontsize=14.2,pad=26,weight="bold",color=ink)
        ax.text(0,1.06,subtitle,transform=ax.transAxes,fontsize=10.2,color="#506271")
        top=3.97 if natural else 1.95
        for idx in range(count):
            col,row=idx%18,idx//18
            ax.add_patch(Rectangle((col+.025,top-row-.80),.82,.80,facecolor=color,edgecolor="white",lw=.5))
        if natural:
            ax.text(0,-.27,result,transform=ax.transAxes,fontsize=11.3,weight="bold",color=ink)
        else:
            ax.text(0,.02,result,transform=ax.transAxes,fontsize=11.3,weight="bold",color=ink)
    fig.text(.055,.067,f"Harbor 的 {h_n} 份回执中 {h_pass} 次通过、{h_n-h_pass} 次失败。源端收集前文件名均不可见，无法据此判定两端是否同分。",fontsize=10.5,color="#455762")
    fig.savefig(ROOT/"audit_figure.png",dpi=180,facecolor="white")
    plt.close(fig)


if __name__=="__main__":
    data = build_rows()
    with (ROOT/"per_task.csv").open("w",encoding="utf-8-sig",newline="") as out:
        w=csv.DictWriter(out,fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)
    write_figure(data)
    print(len(data),"frozen task pairs")
