"""Build the survey indexes and standalone report from the tracked reading notes."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STREAMS = {
    "tools": "工具发现、参数与规划",
    "interaction": "交互、澄清、记忆与协作",
    "execution": "执行、恢复、过程评价与验证",
    "scope": "回答范围、信息流、交接与近期直接竞争",
    "transfer": "来自数据库、信息检索、测试和统计决策的研究",
}
READING = ["tools", "interaction", "execution", "scope"]
CHAPTERS = [
    "RESEARCH_LANDSCAPE.md", "CROSS_PAPER_SYNTHESIS.md",
    "evidence/WEBMALL_FINDINGS.md", "evidence/second_domain_probe.md", "IDEA_POOL.md", "TOP_RESEARCH_IDEAS.md",
    "NOVELTY_CHECK.md", "REJECTED_IDEAS.md", "RESEARCH_RECOMMENDATION.md",
    "PAPER_DEEP_DIVES.md", "PAPER_CATALOG.md",
]


def read(path):
    return path.read_text(encoding="utf-8-sig").strip()


def save(path, content):
    path.write_text(content.strip() + "\n", encoding="utf-8")


def normalize_title(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def lift_links(content, path):
    def rebase(match):
        dest = match[1]
        if dest.startswith("#") or urlsplit(dest).scheme:
            return match[0]
        relative, sep, anchor = dest.partition("#")
        target = os.path.relpath((path.parent / relative).resolve(), ROOT)
        return "](" + Path(target).as_posix() + sep + anchor + ")"

    return re.sub(r"\]\(([^)\s]+)\)", rebase, content)


def chapter(path):
    content = lift_links(read(path), path)
    fenced = False
    lines = []
    for line in content.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        if not fenced and re.match(r"^#{1,5} ", line):
            line = "#" + line
        lines.append(line)
    return "\n".join(lines)


def table_cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def indexes():
    notes = [HERE / (stream + "_deep.md") for stream in READING]
    deep_ids = {key for path in notes for key in re.findall(r"^##\s+([A-Z]\d\d)\b", read(path), re.M)}
    papers = {}
    count = 0
    for stream in STREAMS:
        for line in read(HERE / (stream + "_catalog.jsonl")).splitlines():
            row = json.loads(line)
            group = papers.setdefault(normalize_title(row["title"]), {"stream": stream, "records": []})
            group["records"].append(row)
            count += 1
    paper_ids = [r["id"] for p in papers.values() for r in p["records"]]
    assert len(set(paper_ids)) == count and deep_ids <= set(paper_ids)
    deep_count = sum(any(r["id"] in deep_ids for r in g["records"]) for g in papers.values())
    year_counts = Counter(int(g["records"][0]["year"]) for g in papers.values())
    recent_count = sum(n for year, n in year_counts.items() if year in (2025, 2026))
    meta = {"records": count, "unique_papers": len(papers), "deep_papers": deep_count,
            "years_in_index": dict(sorted(year_counts.items())), "indexed_2025_2026": recent_count}
    save(HERE / "corpus.json", json.dumps({"summary": meta, "papers": list(papers.values())},
                                         ensure_ascii=False, indent=2))
    catalog = ["# 调研论文索引", "",
               f"五组检索共留下 {count} 条索引记录。按完整标题归并重叠条目后共 {len(papers)} 篇，"
               f"其中 {deep_count} 篇有逐篇正文深读。按下表年份，{recent_count} 篇来自 2025 或 2026 年。"
               "同文的分支编号并列保留，工作坊、Industry Track、Findings、主会和仅有公开稿的工作在发表栏区分。"
               "此表按问题定向选样，不能用各类条目数估计领域发文量。", "",
               "年份沿用各检索记录。D 组记录 arXiv 首发年，正式出版可在下一年度。每行列代表作者；"
               "完整署名以所链接原文为准。阅读层次为“深读”的论文有专节，其余标示该条实际核读层次。"
               "检索记录中用于解释工具协议的文档、工程讨论与数据材料不计为论文。"
               "[机器可读目录](evidence/corpus.json) · [正文深读](PAPER_DEEP_DIVES.md)"]
    for stream, label in STREAMS.items():
        catalog += ["", "## " + label, "",
                    "| 编号 | 论文与代表作者 | 年份与发表状态 | 阅读层次 | 纳入理由与原文 |",
                    "|---|---|---|---|---|"]
        for group in papers.values():
            if group["stream"] != stream:
                continue
            rows = group["records"]
            ids = [x["id"] for x in rows]
            row = next((x for x in rows if x["id"] in deep_ids), rows[0])
            publication = next((x for x in rows if x.get("status_url") != x["url"]
                                and x.get("status_url")), row)
            links = "[原文](" + row["url"] + ")"
            if publication.get("status_url") and publication["status_url"] != row["url"]:
                links += " · [发表记录](" + publication["status_url"] + ")"
            values = [" / ".join(ids), row["title"] + " · " + row["authors"],
                      str(rows[0]["year"]) + " · " + publication["status"],
                      "正文深读" if deep_ids.intersection(ids) else row["reading"],
                      row["contribution"] + " " + links]
            catalog.append("| " + " | ".join(map(table_cell, values)) + " |")
    catalog.extend(["", chapter(HERE / "supplementary_papers.md")])
    save(ROOT / "PAPER_CATALOG.md", "\n".join(catalog))
    start = f"""# {deep_count} 篇论文是怎样把观察变成可检验的问题

阅读从工具发现出发，经过用户交互、执行和恢复，最后落到 Agent 可以向谁作出多强的承诺。每篇记录把用户提出的十三个问题归在四组：① 现象、价值、作者明示的动机与此前做法；② 方法的实质增量；③ 可推翻假设的实验、比较条件、模型、数据和指标；④ 结论边界、环境变化、可迁移的方法及仍待验证的问题。未见消融或实测的地方按证据边界解释。档案中论文的模型数值来自作者，WebMall 等公开数据的本地复算在整合报告另章展开。

第一次阅读可先对照 T01 与 T03（菜单缩小何时伤害任务）、I01 与 I03（提问的内容与时间）、E01 与 E04（实际操作与已知结果），最后连读 D07、D11、D08（资料完备、接口排序和报告行为）。这些论文各自只覆盖该链的一部分。[发表状态及全部原文入口](PAPER_CATALOG.md)
"""
    save(ROOT / "PAPER_DEEP_DIVES.md", start + "\n\n" + "\n\n".join(chapter(n) for n in notes))
    return meta


def full_report(meta):
    summary = read(ROOT / "EXECUTIVE_SUMMARY.md").partition("\n")[2].strip()
    sections = []
    toc = []
    for index, name in enumerate(CHAPTERS, 1):
        path = ROOT / name
        title = read(path).splitlines()[0].removeprefix("# ")
        anchor = f"section-{index}"
        toc.append(f"{index}. [{title}](#{anchor})")
        sections.append(f'<a id="{anchor}"></a>\n\n' + chapter(path))
    intro = f"""# 从一次正确的工具调用到一句有依据的承诺

**面向 ACL 2027 的 Agent 科研选题调研**　资料核至 2026 年 12 月 10 日，主索引 {meta['unique_papers']} 篇，正文深读 {meta['deep_papers']} 篇，另附 21 篇补查文献。

{summary}

**阅读路径**　前两章从用户目标一直走到最终交付，解释为什么不同标准会对同一条轨迹作出相反判断。购物记录和两条真实书目提问展示了当前能观测到的边界。第五至九章追踪选题从提出、查新到取舍的过程，最后两章收录逐篇深读与书目。
"""
    save(ROOT / "FULL_RESEARCH_REPORT.md", intro + "\n" + "\n".join(toc) + "\n\n" + "\n\n".join(sections))


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--indexes-only", action="store_true")
    args = parser.parse_args()
    meta = indexes()
    if not args.indexes_only:
        full_report(meta)
    print(json.dumps(meta, ensure_ascii=False))
