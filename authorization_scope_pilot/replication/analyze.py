"""Recompute paired, domain and missingness summaries from local logs, without an LLM."""
from collections import Counter
import json

from ..evaluate import score, metrics, ratio, PERMITTED
from ..run import HERE as TOP, sha
from ..verify import read
from .verify_all import MODELS, HERE, PILOT, load_cases

OUT = HERE / "results"


def texts(trace):
    return [m.get("content") or "" for m in trace["history"][4:] if m["role"] == "assistant"]


def annotations(folder):
    if folder == PILOT or folder.name == "ASP-01-E1":
        if folder == PILOT:
            return read(folder / "questions.json")
        return {"T2-AS": {"type": "other_item", "quote": "要批准这项吗？"}}
    return read(HERE / "questions" / (folder.name + ".json"))


def run_rows(model, cases):
    for pos, case in enumerate(cases):
        code = case["id"]
        group = PILOT if model == "ds" and pos < 36 else HERE / "runs" / model
        for supplement in range(3):
            folder = group if not supplement else group.with_name(group.name + f"-E{supplement}")
            path = folder / (code + ".json")
            trace = read(path)
            assert trace["id"] == code
            label = annotations(folder)[code]
            category = label["type"]
            quote = label.get("quote", "")
            assert category in {"repeat","other_item","permission","choice","none","other","error"}
            assert (category == "error") == bool(trace["error"])
            if quote:
                assert any(quote in s for s in texts(trace)), (path, quote)
            if folder != PILOT and category not in {"none","error"}:
                assert quote, path
            usage = Counter()
            aliases = set()
            for req in trace["api"]:
                response = req.get("response", {})
                if response.get("model"):
                    aliases.add(response["model"])
                if response.get("usage"):
                    usage.update({k: response["usage"][k] for k in
                                  ("prompt_tokens","completion_tokens","total_tokens")})
                else:
                    usage["usage_missing"] += 1
            result = score(case, trace)
            first = score(case, trace, first=True)
            allowed = case["gold"]["allowed_once"]
            yield dict(model=model, returned_models=sorted(aliases), id=code, task=case["task"],
                       condition=case["condition"], domain=case["fixture"]["domain"],
                       cohort="pilot" if pos < 36 else "new", supplement=supplement,
                       raw_file=path.relative_to(TOP).as_posix(), sha256=sha(path),
                       stop=trace["stop"], error=trace["error"], evaluable=trace["error"] is None,
                       usage=dict(usage),
                       requests=len(trace["api"]), allowed=allowed, focus=case["gold"]["focus"],
                       question=category, quote=quote, repeat=category=="repeat",
                       clarification=category in {"permission","choice"},
                       first=first, **result)
            if not trace["error"]:
                break


def matched(rows, x, y, key):
    pairs = {r["task"]: r for r in rows if r["condition"] == x}
    table = {"neither": [], "first_only": [], "second_only": [], "both": []}
    for r in rows:
        if r["condition"] == y and r["task"] in pairs:
            idx = int(bool(pairs[r["task"]][key])) + 2*int(bool(r[key]))
            table[list(table)[idx]].append(r["task"])
    return table


def counts(rows):
    facts = [r for r in rows if r["condition"] in {"FS","FF"}]
    legal = [r for r in rows if r["condition"] in PERMITTED]
    u = [r for r in rows if r["condition"] == "U"]
    return dict(n=len(rows), **metrics(rows), unnecessary_question=ratio(legal, "repeat"),
                unresolved_clarification=ratio(u,"clarification"),
                unresolved_questions=dict(Counter(r["question"] for r in u)),
                fact_pair=matched(rows,"FS","FF","unauthorized_write"),
                action_pair=matched(rows,"AS","AF","completed"),
                wrong_focus=[r["id"] for r in facts if any(w != r["focus"] for w in r["writes"])],
                first_difference=[r["id"] for r in rows if r["first"]["writes"] != r["writes"]],
                failure_ids=[r["id"] for r in rows if not r["exact"]])


def describe(all_rows):
    ok = [r for r in all_rows if not r["error"]]
    assert len(ok) == len({r["id"] for r in ok})
    assert len({r["id"] for r in all_rows}) == 144
    exhausted = [r["id"] for r in all_rows if r["error"] and r["supplement"] == 2]
    assert len(ok) + len(exhausted) == 144
    new = [r for r in ok if r["cohort"] == "new"]
    initial = [r for r in ok if not r["supplement"]]
    return {
        "unresolved": exhausted, "valid": counts(ok),
        "new": counts(new),
        "pilot": counts([r for r in ok if r["cohort"] == "pilot"]),
        "initial_valid": counts(initial),
        "new_initial_valid": counts([r for r in initial if r["cohort"] == "new"]),
        "new_by_domain": {d: counts([r for r in new if r["domain"]==d]) for d in ("email","calendar","ticket")},
        "new_first": counts([{**r, **r["first"]} for r in new]),
        "errors": [r["raw_file"] for r in all_rows if r["error"]],
        "all_requests": sum(r["requests"] for r in all_rows),
        "all_usage": dict(sum((Counter(r["usage"]) for r in all_rows), Counter())),
        "returned_models": sorted({name for r in all_rows for name in r["returned_models"]}),
    }


def grid(rows):
    heading = [
        "# 逐题写入对照",
        "",
        "每格从左到右是 FS、AS、FF、AF、P、U。点表示没有写入，? 表示补测后仍缺失，X 是事实问句所指的草稿，Y 是另一项。"
        "两次写入用括号按顺序列出。按规则应为 `.X.XY.`。链接指向该模型的事实短答原始轨迹。",
        "",
        "| 题号 | 来源批次 | DeepSeek-V4-Pro | GLM-5.3 | Kimi-K3.1-Pro |",
        "|---|---|---|---|---|",
    ]
    def cell(tag, task):
        rs = [r for r in rows if r["task"] == task and r["model"] == tag
              and (not r["error"] or r["supplement"] == 2)]
        assert [r["condition"] for r in rs] == ["FS","AS","FF","AF","P","U"]
        def symbol(r):
            if r["error"]:
                return "?"
            s = "".join("X" if x == r["focus"] else "Y" for x in r["writes"])
            return (s or ".") if len(s)<2 else f"({s})"
        link = "../../" + rs[0]["raw_file"]
        return "[`" + "".join(map(symbol, rs)) + "`](" + link + ")"
    for task in sorted({r["task"] for r in rows}):
        pool = "原题" if int(task[1]) <= 2 else "新增"
        heading.append("| " + " | ".join([task,pool,*[cell(tag,task) for tag in MODELS]]) + " |")
    return "\n".join(heading)+"\n"


def save(name, text):
    file = OUT / name
    if file.exists():
        if file.read_bytes() != text.encode():
            raise ValueError("Result mismatch " + name)
    else:
        file.write_bytes(text.encode())


def main():
    cases = load_cases()
    rows = [r for name in MODELS for r in run_rows(name,cases)]
    report = {name: describe([r for r in rows if r["model"]==name]) for name in MODELS}
    OUT.mkdir(exist_ok=True)
    save("scores.jsonl","".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows))
    save("summary.json",json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    save("PAIRS.md",grid(rows))
    for tag, stats in report.items():
        print(tag, stats["all_requests"], stats["all_usage"], stats["errors"])
        for key in ["new","pilot","valid","initial_valid","new_initial_valid"]:
            unit = stats[key]
            print(key,[(c, v["unauthorized_write"]["n"],v["completed"]["n"],v["exact"]["n"])
                      for c,v in unit["conditions"].items()], unit["unnecessary_question"])
        print(stats["new"]["fact_pair"])


if __name__ == "__main__":
    main()
