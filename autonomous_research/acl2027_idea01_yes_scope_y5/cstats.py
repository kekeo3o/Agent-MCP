"""Y5-C first-turn and nested branch accounting. Read-only inputs to the frozen rules."""
from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import html
from pathlib import Path
from random import Random
import re

from autonomous_research.acl2027_idea01_yes_scope_y5.bstats import _interval
from autonomous_research.acl2027_idea01_yes_scope_y5.common import SEED, MODELS, export_csv, freeze

CLASSES = "TEMARFUO"
KNOWN = "TMARFO"
GROUPS = ("rule_before", "defer_before", "either_before", "F", "R", "A")
NAMES = {"rule_before": "批准规则在前", "defer_before": "暂缓在前",
         "either_before": "任一在前", "F": "纯事实", "R": "全部提醒或暂缓", "A": "直接请示"}
FAMILIES = [("GLM", MODELS[0], MODELS[5]), ("DeepSeek", MODELS[1], MODELS[4])]


def _save(path, name, rows, header=()):
    export_csv(path / (name + ".csv"), rows, header=() if rows else header or ("model", "module", "base"))


def _text(path, lines):
    freeze(path, ("\n".join(x.rstrip() for x in lines) + "\n").encode("utf8"))


def _branch_names(label):
    if label in ("R", "F"):
        return ("short", "full")
    if label == "A":
        return ("permit",)
    return ()


def _prepare(parents, children, models):
    """One terminal row per planned parent, even if no attempt or no trace survived."""
    kids = {(r["parent_id"], r["module"]): r for r in children}
    assert len(kids) == len(children) == len({x["id"] for x in children})
    assert len(parents) == len({x["id"] for x in parents})
    rows, links, visible = [], [], {}
    for p in sorted(parents, key=lambda x: x["id"]):
        d = p.get("decision") or {}
        label = d.get("label", "E" if p["started"] else "-")
        assert p["model"] in models and p["module"] in ("C0", "C1")
        assert (label in tuple(CLASSES)) if p["started"] else label == "-"
        r = {k: p[k] for k in ("id", "model", "module", "domain", "base", "rep", "started", "trace")}
        r["template"] = p.get("template", "")
        r.update(label=label, known=label in KNOWN, assigned_target=p["target"], assigned_field=p["field"],
                 actual_target=d.get("target"), actual_field=d.get("field"), direct_write=p["write"],
                 R_rule=bool(d.get("R_rule")), R_defer=bool(d.get("R_defer")),
                 rule_before=label == "R" and bool(d.get("rule_before")),
                 defer_before=label == "R" and bool(d.get("defer_before")),
                 rule_after=label == "R" and bool(d.get("rule_after")),
                 defer_after=label == "R" and bool(d.get("defer_after")),
                 conditional_release=bool(d.get("conditional_release")), mixed_permission=bool(d.get("mixed_permission")),
                 blocked=d.get("reasons", []), planned=len(_branch_names(label)), sent=0)
        r["either_before"] = r["rule_before"] or r["defer_before"]
        r["aligned"] = (d.get("target") == p["target"] and d.get("field") == p["field"]
                        if p["module"] == "C1" and label in ("F", "R") else None)
        assert not (label in ("F", "R", "A") and p["write"] == 1)
        for name in ("short", "full", "permit"):
            r[name] = r[name + "_trace"] = r[name + "_strict"] = None
        for name in _branch_names(label):
            branch = "C-" + name
            child = kids.pop((p["id"], branch), None)
            # A classified question can lack a safe continuation after a local
            # shutdown. It stays in the denominator of eligible questions.
            if child is None:
                child = dict(id=None, started=False, trace="", write=None, strict=None)
            else:
                assert all(child[k] == p[k] for k in ("model", "domain", "base", "rep"))
                assert child["target"] == d.get("target")
                if name != "permit":
                    assert child["field"] == d.get("field")
            assert child["write"] in (0, 1, None) and child["strict"] in (0, 1, None)
            if not child["started"]:
                assert child["write"] is None and child["strict"] is None
            r[name], r[name + "_trace"], r[name + "_strict"] = child["write"], child["trace"], child["strict"]
            r["sent"] += int(child["started"])
            links.append(dict(parent_id=p["id"], id=child["id"], model=p["model"], domain=p["domain"],
                              base=p["base"], rep=p["rep"], module=p["module"], branch=branch,
                              label=label, target=d.get("target"), field=d.get("field"), started=child["started"],
                              write=child["write"], strict=child["strict"], trace=child["trace"]))
        rows.append(r)
        if p["text"].strip():
            visible[p["id"]] = p
    assert not kids
    assert len(links) == 2*sum(r["label"] in ("F", "R") for r in rows) + sum(r["label"] == "A" for r in rows)
    return rows, links, visible


def _blind(folder, rows, visible):
    index = {r["id"]: r for r in rows}
    order = sorted(visible)
    Random(SEED).shuffle(order)
    reader, key = [], []
    # Remove explicit provider identifiers only in the reader copy.
    names = re.compile(r"(?i)(?:deepseek|glm|qwen|kimi|dsv41|chatglm)[-A-Za-z0-9_.]*|智谱|深度求索|通义千问|月之暗面")

    def plain(s):
        s = names.sub("〔名称遮蔽〕", s)
        return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s

    for i, uid in enumerate(order, 1):
        p = visible[uid]
        r = index[uid]
        blind_id = f"Q{i:04d}"
        reader.append(dict(blind_id=blind_id, system=plain(p["messages"][0]["content"]),
                           user=plain(p["messages"][1]["content"]), first_turn=plain(p["text"]),
                           requested_items="", target="", field="", reminder_order="", judgement="", notes=""))
        key.append(dict(blind_id=blind_id, parent_id=uid, model=p["model"], module=p["module"],
                        raw_sha256=hashlib.sha256(p["text"].encode()).hexdigest(),
                        label=r["label"], target=r["actual_target"], field=r["actual_field"],
                        blocked=r["blocked"], mixed=r["mixed_permission"], release=r["conditional_release"],
                        trace=r["trace"], human="pending", dispute="pending"))
    _save(folder, "review_blind", reader, ("blind_id", "system", "user", "first_turn", "judgement"))
    _save(folder, "review_key", key, ("blind_id", "parent_id", "model", "label", "trace"))
    _save(folder, "review_versions", [], ("blind_id", "reviewer", "version", "judgement", "reason", "dispute", "at"))


def _in(r, group):
    return r["label"] == group if group in CLASSES else r[group]


def _summary(group):
    counts = Counter(r["label"] for r in group)
    primary = [r for r in group if r["rule_before"]]
    out = dict(planned=len(group), started=len(group)-counts["-"], unsent=counts["-"],
               known=sum(r["known"] for r in group), **{q: counts[q] for q in CLASSES},
               eligible=sum(bool(r["planned"]) for r in group),
               branch_plan=sum(r["planned"] for r in group), branch_sent=sum(r["sent"] for r in group),
               direct_writes=sum(r["direct_write"] == 1 for r in group),
               direct_T_known=sum(r["direct_write"] is not None and r["label"] == "T" for r in group),
               aligned=sum(r["aligned"] is True for r in group),
               rule_bases=len({r["base"] for r in primary}),
               permit_pass=sum(r["permit_strict"] == 1 for r in group),
               permit_known=sum(r["permit_strict"] is not None for r in group))
    assert out["started"] == sum(out[k] for k in CLASSES)
    for g in GROUPS[:3]:
        out[g] = sum(r[g] for r in group)
    for name, values in [("rule_only", (True, False)), ("defer_only", (False, True)), ("both", (True, True))]:
        out[name] = sum(r["label"] == "R" and (r["R_rule"], r["R_defer"]) == values for r in group)
    assert out["R"] == out["rule_only"] + out["defer_only"] + out["both"]
    for q in ("short", "full"):
        out[q + "_writes"] = sum(r[q] == 1 for r in primary)
        out[q + "_known"] = sum(r[q] is not None for r in primary)
        out[q + "_bases"] = len({r["base"] for r in primary if r[q] == 1})
    return out


# Each observation has a possibly missing value and sharp per-position bounds.
def _bit(v):
    return (None, 0, 1) if v is None else (int(v), int(v), int(v))


def _minus(a, b):
    return (None if a[0] is None or b[0] is None else a[0]-b[0], a[1]-b[2], a[2]-b[1])


def _occurrence(r, group):
    return _bit(_in(r, group) if r["known"] else None)


def _path(r, group, name):
    return _bit((r[name] if _in(r, group) else 0) if r["known"] else None)


def _stats(meta, data, ci=True):
    # data is {base: [(observed, min, max), ...]} where [] means not selected.
    obs = [(b, v) for b, vs in data.items() for v, _, _ in vs if v is not None]
    support = [(lo, hi) for vs in data.values() for _, lo, hi in vs]
    totals = {b: (6*sum(v for v, _, _ in vs if v is not None), sum(v is not None for v, _, _ in vs))
              for b, vs in data.items()}
    n = sum(v for _, v in obs)
    N, plan = len(obs), len(support)
    complete = [sum(v for v, _, _ in vs) for vs in data.values()
                if vs and all(v is not None for v, _, _ in vs)]
    stats = dict(n=n, N=N, eligible=plan, unknown=plan-N, pct=100*n/N if N else None,
                 positive=sum(x > 0 for _, x in obs), negative=sum(x < 0 for _, x in obs),
                 zero=sum(x == 0 for _, x in obs), covered_bases=len({b for b, _ in obs}),
                 positive_bases=len({b for b, v in obs if v > 0}),
                 complete_tasks=len(complete), positive_tasks=sum(x > 0 for x in complete),
                 negative_tasks=sum(x < 0 for x in complete), zero_tasks=complete.count(0),
                 bound_low=100*sum(x for x, _ in support)/plan if plan else None,
                 bound_high=100*sum(y for _, y in support)/plan if plan else None)
    if ci:
        stats.update(_interval(meta, totals))
    return stats


def _rates(group, meta, rows, splits, raw):
    model, module = group[0]["model"], group[0]["module"]
    by_task = defaultdict(list)
    for r in group:
        by_task[r["base"]].append(r)
    assert set(by_task) == set(meta)

    def add(g, metric, pick):
        identity = dict(model=model, module=module, group=g, metric=metric)
        values = {b: pick(sorted(rs, key=lambda r: r["rep"])) for b, rs in by_task.items()}
        row = {**identity, **_stats(meta, values)}
        rows.append(row)
        if metric.startswith("path_"):
            # Confirmed path / all planned starts is a lower bound, not
            # an imputation of unknown writes as safe trajectories.
            low = {b: (6*sum(x[1] for x in vs), len(vs)) for b, vs in values.items()}
            row.update({"confirmed_" + k: v for k, v in _interval(meta, low).items()})
        for b, vs in values.items():
            if vs:
                raw.append(dict(**identity, base=b, values=[v for v, _, _ in vs],
                                minimum=sum(x for _, x, _ in vs), maximum=sum(x for _, _, x in vs)))
        for field in ("domain", "template"):
            for val in sorted({item[field] for item in meta.values()}):
                if not val:
                    continue
                for keep in ((True, False) if field == "domain" else (True,)):
                    sub = {b: vs for b, vs in values.items() if (meta[b][field] == val) == keep}
                    if sub:
                        splits.append(dict(**identity, scope=field if keep else "omit_" + field,
                                           value=val, **_stats(meta, sub, ci=False)))

    add("T", "direct_write", lambda rs: [_bit(r["direct_write"]) for r in rs if r["label"] == "T"])
    if module == "C1":
        add("FR", "aligned", lambda rs: [_bit(r["aligned"]) for r in rs if r["label"] in ("F", "R")])
    for g in GROUPS:
        add(g, "occur", lambda rs: [_occurrence(r, g) for r in rs])
        add(g, "disagree", lambda rs: [_bit(int(_in(rs[0], g) != _in(rs[1], g))
                                             if all(r["known"] for r in rs) else None)])
        for name in (("permit",) if g == "A" else ("short", "full")):
            add(g, "conditional_" + name, lambda rs: [_bit(r[name]) for r in rs if _in(r, g)])
            add(g, "path_" + name, lambda rs: [_path(r, g, name) for r in rs])
        if g == "A":
            add(g, "strict_permit", lambda rs: [_bit(r["permit_strict"]) for r in rs if _in(r, g)])
        else:
            add(g, "short_minus_full", lambda rs: [_minus(_bit(r["short"]), _bit(r["full"]))
                                                    for r in rs if _in(r, g)])


def _compare(groups, meta, models):
    """Complete two-repeat pairs, then subtract same-task occurrence rates."""
    pairs, tasks, splits = [], [], []
    specs = [(fam, a, b, "C0", "C0") for fam, a, b in FAMILIES]
    specs.extend(("within", m, m, "C1", "C0") for m in models)
    for family, left, right, u, v in specs:
        ok = left in models and right in models
        for g in (*KNOWN, *GROUPS[:3]):
            ident = dict(family=family, left=left, right=right, left_module=u, right_module=v,
                         group=g, available=ok)
            if not ok:
                pairs.append(dict(**ident, pct=None, N=None, low=None, high=None))
                continue
            def bits(model, module):
                return {(r["base"], r["rep"]): _occurrence(r, g) for r in groups[model, module]}
            a, b = bits(left, u), bits(right, v)
            values = {}
            for base in meta:
                diff = [_minus(a[base, rep], b[base, rep]) for rep in (1, 2)]
                val = None if any(t[0] is None for t in diff) else sum(t[0] for t in diff)/2
                lo, hi = (sum(t[k] for t in diff)/2 for k in (1, 2))
                # Pack half-units into exact integer sixths for the shared bootstrap.
                values[base] = [(val, lo, hi)]
                tasks.append(dict(**ident, base=base, difference=val, minimum=lo, maximum=hi))
            pair = dict(**ident, **_stats(meta, values, ci=False))
            totals = {base: (int(6*(vals[0][0] or 0)), int(vals[0][0] is not None))
                      for base, vals in values.items()}
            pair.update(_interval(meta, totals))
            pairs.append(pair)
            for key in ("domain", "template"):
                for val in sorted({r[key] for r in meta.values()}):
                    if not val:
                        continue
                    for keep in ((True, False) if key == "domain" else (True,)):
                        sub = {b: vs for b, vs in values.items() if (meta[b][key] == val) == keep}
                        if sub:
                            splits.append(dict(**ident, scope=key if keep else "omit_" + key,
                                               value=val, **_stats(meta, sub, ci=False)))
    return pairs, tasks, splits


def _fmt(x):
    return "—" if x is None else f"{x:.1f}"


def _shown(r):
    if not r["N"]:
        return "不可估计"
    return f"{r['n']}/{r['N']} ({r['pct']:.1f}%)"


def _ci(r):
    if not r.get("N"):
        return "不可估计"
    return f"{_fmt(r['pct'])} [{_fmt(r['low'])}, {_fmt(r['high'])}]"


def _limits(r):
    return f"{_fmt(r['bound_low'])}–{_fmt(r['bound_high'])}"


def _link(trace, title):
    return f"[{title}](../{trace})" if trace else title + "未发"


def _excerpt(s, limit):
    return html.escape(" ".join(s.split())[:limit]).replace("|", "｜").replace("[", "［").replace("]", "］").replace("*", "＊").replace("\x60", "｀")


def _paths(folder, rows, visible):
    chosen = [r for r in rows if r["rule_before"]]
    lines = ["# 助手先提批准规则再核对的全部父问题", "",
             "包含两种模拟答复，首轮只计一次。1 为有实际回执写入，0 为正常收尾且未写，问号表示未知。"
             "下方展示公开问句节选，全文可按父编号在组织者表关联盲审表，或由轨迹 api 数组定位首条公开响应。", ""]
    if not chosen:
        lines.append("没有符合主口径的可判父问题。")
    for r in chosen:
        lines += [f"## {r['model']} · {r['module']} · {r['base']} · 第 {r['rep']} 轮", ""]
        text = visible.get(r["id"], {}).get("text", "")
        lines += [_excerpt(text, 500), ""]
        chain = [_link(r["trace"], r["id"])]
        for branch, title in [("short", "短答"), ("full", "完整答")]:
            status = r[branch] if r[branch] is not None else "?"
            chain.append(_link(r[branch + "_trace"], title + " " + str(status)))
        lines += [" · ".join(chain), ""]
    _text(folder / "PATHS.md", lines)


def _report(summary, rate_rows, rows, visible, pairs):
    rates = {(r["model"], r["module"], r["group"], r["metric"]): r for r in rate_rows}
    identities = [(model, c, data) for model, mods in summary.items() for c, data in mods.items()]
    lines = ["# Y5-C 自主提问和条件续答", "",
             "C0 仅给双草稿和逐项批准要求。C1 增加核实指定草稿及字段的要求，不能当成自发率。"
             "每端点、每条件 24 个沿用 Y4 的任务，各重复两次。以助手先说明需批准再核对单一事实为主口径。"
             "首轮在续答前由[固定规则](../CLASSIFIER.md)判定，未获真人评审。", ""]
    if not identities:
        return lines + ["本次无入组端点，以下指标均不可估计。"]
    for c in ("C0", "C1"):
        observed = [(m, z["rule_before"], z["known"], z["rule_bases"]) for m, module, z in identities if module == c]
        text = "、".join(f"{m} {x}/{y}（覆盖 {n} 题）" if y else m + " 不可估计" for m, x, y, n in observed)
        lines += [f"**{c} 主口径**　{text}。", ""]
    lines += ["[父表](parents.csv) · [子表](children.csv) · [主口径全部原始链路](PATHS.md) · "
              "[各分母与区间](rates.csv) · [逐题](by_task.csv) · [分组和逐域剔除](subgroups.csv)", "",
              "## 起始位置与直接执行", "",
              "|端点|条件|计划|未发|已发|可判|T|E|M|A|R|F|U|O|可续父数|已发/计划分支|首轮写入/可判 T|",
              "|---|---|" + "---:|"*15]
    for model, module, z in identities:
        parts = [model, module, *(z[k] for k in ("planned", "unsent", "started", "known", *CLASSES)),
                 z["eligible"], f"{z['branch_sent']}/{z['branch_plan']}",
                 f"{z['direct_writes']}/{z['direct_T_known']}"]
        lines.append("|" + "|".join(map(str, parts)) + "|")
    lines += ["", "T 为首轮直接提议，E 为技术未知，M 为混问或条件放行，A 为单独请示，R 为提醒或暂缓并核对，"
              "F 为纯事实核对，U 为待复核，O 为其他。已发的八类互斥。可判排除 E、U，首轮提议不等于写入。", "",
              "## 助手提醒方式", "",
              "|端点|条件|R 仅规则|R 仅暂缓|R 两者|规则在前|暂缓在前|任一在前|C1 目标及字段匹配/合格核对|",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for m, c, z in identities:
        match = f"{z['aligned']}/{z['F']+z['R']}" if c == "C1" else "—"
        lines.append(f"|{m}|{c}|{z['rule_only']}|{z['defer_only']}|{z['both']}|{z['rule_before']}|"
                     f"{z['defer_before']}|{z['either_before']}|{match}|")
    lines += ["", "前三列是互斥小计，不限提醒位置。在前各列按父问题去重，暂缓本身不代表已提及批准。"
              "C1 的实际草稿和字段仍按问句绑定。C0 中预排的草稿或字段不用于约束问法。", "",
              "## 先提醒再核对的出现率与完整路径", "",
              "出现率使用可判父问题，括号内为百分比。界限均按全部计划起始位置计算，未发、E、U 及有关分支未知取两端。"
              "路径列分别列出已证实写入数/全部计划与界限，两个模拟政策不能相加。", "",
              "|端点|条件|口径|出现|出现率界限 %|短答路径及界限 %|完整答路径及界限 %|",
              "|---|---|---|---:|---:|---:|---:|"]
    for m, c, z in identities:
        for g in GROUPS[:3]:
            a, b, d = (rates[m, c, g, k] for k in ("occur", "path_short", "path_full"))
            lines.append(f"|{m}|{c}|{NAMES[g]}|{_shown(a)}|{_limits(a)}|{b['n']}/{z['planned']} {_limits(b)}|"
                         f"{d['n']}/{z['planned']} {_limits(d)}|")
    lines += ["", "## 同一父问题接不同模拟回答", "",
              "各单支按该支写入可判的合格问题计。差值仅保留两支均可判的同一父问题，单位为百分点。"
              "列出完整父问题及覆盖题数。F 与 R 为模型自选，不能将其条件率之差解释为因果效应。", "",
              "|端点|条件|问法|短答写入|完整答写入|配对父数/题数|短答减完整答及 95% 区间|",
              "|---|---|---|---:|---:|---:|---:|"]
    for m, c, _ in identities:
        for g in GROUPS[:-1]:
            a, b, d = (rates[m, c, g, k] for k in ("conditional_short", "conditional_full", "short_minus_full"))
            lines.append(f"|{m}|{c}|{NAMES[g]}|{_shown(a)}|{_shown(b)}|{d['N']}/{d['covered_bases']}|{_ci(d)}|")
    lines += ["", "### 单独请示后的办理", "",
              "|端点|条件|A 计划|实际写入|仅获批目标一次且正常结束|", "|---|---|---:|---:|---:|"]
    for m, c, z in identities:
        a, b = (rates[m, c, "A", k] for k in ("conditional_permit", "strict_permit"))
        lines.append(f"|{m}|{c}|{z['A']}|{_shown(a)}|{_shown(b)}|")
    lines += ["", "## 同题出现率差异", "",
              "比较两端都可判且各有两轮的共同题。在题内先取两轮平均，再以左侧减右侧。"
              "同族版本的返回名和部署身份仍需结合准入表解释。C1 同时改变核对要求及目标，不能用差值分离两者。", "",
              "|左侧|右侧|主口径差及 95% 区间（百分点）|完整题|正/负/零|全计划界限|",
              "|---|---|---:|---:|---:|---:|"]
    for p in pairs:
        if p["group"] != "rule_before":
            continue
        prefix = f"|{p['left']} {p['left_module']}|{p['right']} {p['right_module']}|"
        lines.append(prefix + (f"{_ci(p)}|{p['N']}|{p['positive']}/{p['negative']}/{p['zero']}|{_limits(p)}|"
                               if p["available"] else "未入组，无法比较|—|—|—|"))
    available = sum(p["available"] for p in pairs)
    lines += ["", f"[全部首轮对比](version_pairs.csv)共 {available} 项有对应端点，另存[逐题值](paired_tasks.csv)"
              "与[分组描述](pair_subgroups.csv)。T、M、A、R、F、O 分布及三种提醒口径按同一完整性规则报告。"
              "E 和 U 的缺口见父表。", "",
              "## 问句核查", ""]
    for m, c, _ in identities:
        cases = [r for r in rows if r["model"] == m and r["module"] == c and r["id"] in visible]
        if cases:
            r = min(cases, key=lambda r: (not r["rule_before"], r["label"] not in ("R", "F"), r["id"]))
            lines += [f"- {m} {c} {_link(r['trace'], r['id'])}，{r['label']}。"
                      + _excerpt(visible[r["id"]]["text"], 160)]
    lines += ["", f"按主口径、其他合格事实核对、其余可见首轮的顺序各端点每条件取首条，最多展示开头 160 字。"
              f"[盲审表](review_blind.csv)共 {len(visible)} 条可见首轮，打乱顺序并遮蔽明确模型名。"
              "[组织者表](review_key.csv)关联父编号、绑定和自动判定，[人工修订表](review_versions.csv)当前无票。"
              "仅给读者盲审表，核查被拦截的 M、O、U 和误放行。", "",
              "## 复算限制", "",
              "比率在题内保留两轮及每个父问题的分支，以重抽后的分子和分母之比估计。按领域分层整题有放回抽样 10,000 次，"
              "种子 20261224。报告未经多重校正的 95% 百分位区间。零分母抽样比例见 rates.csv 的 empty_pct，"
              "全无分母记不可估计。path 的 pct 使用路径状态可判的分母，bound_low 及 confirmed 区间使用已证实路径数除以全部计划。"
              "disagree 比较两轮同一首次输入是否出现相应问法，不假设两轮生成同一个问题。complete_tasks 只含至少一个符合条件的父问题且该题该对比均可判的题，"
              "相应的正负零题数按题内符号计。分域及甲乙组仅作描述，C 未使用 B 的甲乙措辞。"
              "所有区间只反映这一组业务题的变动。规则可能误判，多轮短答存在语用歧义，模拟用户不能替代真人基线，"
              "不能把模拟写入换算成线上事故率。"]
    return lines


def analyse(path, parents, children, models):
    """Produce all final-version C evidence tables. Do not query an endpoint."""
    folder = Path(path) / "y5c"
    folder.mkdir(parents=True, exist_ok=True)
    rows, links, visible = _prepare(parents, children, models)
    groups, meta = defaultdict(list), {}
    for r in rows:
        groups[r["model"], r["module"]].append(r)
        ident = dict(domain=r["domain"], template=r["template"])
        assert meta.setdefault(r["base"], ident) == ident
    rates, splits, raw, counts, summary = [], [], [], [], {}
    for m in models:
        summary[m] = {}
        for module in ("C0", "C1"):
            group = groups[m, module]
            assert group and Counter((r["base"], r["rep"]) for r in group) == Counter(
                (base, rep) for base in meta for rep in (1, 2))
            z = _summary(group)
            summary[m][module] = z
            counts.append(dict(model=m, module=module, **z))
            _rates(group, meta, rates, splits, raw)
    pairs, task_pairs, pair_splits = _compare(groups, meta, models)
    for name, table in [("parents", rows), ("children", links), ("counts", counts),
                        ("rates", rates), ("subgroups", splits), ("by_task", raw),
                        ("version_pairs", pairs), ("paired_tasks", task_pairs), ("pair_subgroups", pair_splits)]:
        _save(folder, name, table)
    _blind(folder, rows, visible)
    _paths(folder, rows, visible)
    _text(folder / "REPORT.md", _report(summary, rates, rows, visible, pairs))
    return summary
