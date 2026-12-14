"""Build the Phase 3 AllTools comparison from saved results; no API or MCP calls."""

import argparse
import json
import os
import re
from collections import Counter
from pathlib import Path
from statistics import median
from urllib.parse import quote


PROJECT = Path(__file__).resolve().parents[1]
HISTORY = PROJECT / "results" / "phase3" / "exp17"
MODELS = ("Qwen4-35B-A3B", "DeepSeek-V4-Pro", "GLM-5.3")
BASELINES = {
    "1.7B v1": HISTORY / "qwen17_public10_v1" / "per_sample_results.json",
    "8B v2": HISTORY / "qwen8b_public10_v2" / "per_sample_results.json",
    "8B 原生 v3": HISTORY / "qwen8b_native_public10_v3" / "parallel_per_sample_results.json",
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_baselines():
    groups = {}
    for label, path in BASELINES.items():
        rows = [r for r in read_json(path) if r["condition"] == "all_tools"]
        tasks = {r["task_id"]: r for r in rows}
        if len(rows) != 10 or len(tasks) != 10 or any(
            type(row["official_task_success"]) is not bool for row in rows
        ):
            raise ValueError(f"Historical AllTools panel is incomplete: {path}")
        groups[label] = tasks
    first, *others = groups.values()
    if any(set(other) != set(first) for other in others):
        raise ValueError("Historical task IDs disagree across protocols")
    return groups


def load_current(run, tasks):
    rows = {}
    for parent, dirs, files in os.walk(run):
        dirs[:] = [d for d in dirs if d not in {"sandbox", "attempts", "archive", "archives", "__pycache__"}]
        if "result.json" not in files:
            continue
        path = Path(parent) / "result.json"
        result = read_json(path)
        key = (result["model"], result["task_id"])
        if key in rows or key[0] not in MODELS or key[1] not in tasks:
            raise ValueError(f"Duplicate or unexpected model/task pair: {key}, {path}")
        outcome = result["official_task_success"]
        if outcome is not None and type(outcome) is not bool:
            raise ValueError(f"Invalid official outcome: {path}")
        code = result.get("verifier_returncode")
        if outcome is not None and (code is None or outcome != (code == 0)):
            raise ValueError(f"Official outcome disagrees with verifier exit code: {path}")
        rows[key] = (path, result)
        dirs.clear()
    return rows


def cell(value):
    if value is None:
        return "—"
    if isinstance(value, (list, dict)):
        value = json.dumps(value, ensure_ascii=False)
    value = re.sub(r"(?i)\bsk-[a-z0-9_-]{12,}", "[REDACTED]", str(value))
    return " ".join(value.split()).replace("|", "&#124;").replace("<", "&lt;").replace(">", "&gt;")


def link(label, path, dest):
    path = path.resolve()
    base = dest.parent.resolve()
    target = Path(os.path.relpath(path, base)) if path.drive == base.drive else path
    return f"[{label}]({quote(target.as_posix(), safe='/:.-_')})"


def count(value):
    if isinstance(value, (list, dict)):
        return len(value)
    return value


def metric(row, field):
    return cell(count(row.get(field)))


def trace_dir(run, path, row):
    trace = (run / row["trace"]).resolve() if row.get("trace") else path.parent
    if not trace.is_relative_to(run.resolve()):
        raise ValueError("Trial trace leaves the run directory")
    return trace


def verifier_finding(trace):
    for filename in ("verifier_stdout.log", "verifier_stderr.log"):
        path = trace / filename
        if path.is_file():
            for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                if "❌" in line:
                    return cell(line.partition("❌")[2].strip())[:220]
    return ""


def breakdown(counts):
    return "、".join(f"{cell(name)} × {n}" for name, n in counts.most_common()) or "—"


def render(run, dest):
    old = load_baselines()
    v3 = old["8B 原生 v3"]
    data = load_current(run, v3)
    lines = [
        "# MCPMark Phase 3 鹏城 API 全工具基线",
        "",
        f"实验面板含 {len(v3)} 个相同的公开文件系统任务、3 个指定模型，每个模型和任务只计一次。"
        f"当前有 {len(data)}/30 条最终记录。完成判定采用各任务官方验证器的退出码。",
        "",
        "| 模型 | 已有记录 / 计划 | 成功 / 可判分 | 验证失败 | 基础设施中断或未判分 | 待记录 | 相对 8B v3 新增成功 / 丢失成功¹ |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    qualified = []
    rank = []
    for model in MODELS:
        rows = [r for (m, _), (_, r) in data.items() if m == model]
        judged = [r for r in rows if r["official_task_success"] is not None]
        wins = sum(r["official_task_success"] for r in judged)
        gain = sum(r["official_task_success"] and not v3[r["task_id"]]["official_task_success"] for r in judged)
        loss = sum(not r["official_task_success"] and v3[r["task_id"]]["official_task_success"] for r in judged)
        if len(judged) == 10:
            rank.append((wins, model))
            if wins >= 6:
                qualified.append(model)
        lines.append(f"| {model} | {len(rows)}/10 | {wins}/{len(judged)} | {len(judged)-wins} | "
                     f"{len(rows)-len(judged)} | {10-len(rows)} | {gain} / {loss} |")
    lines += [
        "",
        "¹ 只在本轮有官方判分的同一任务上与 v3 配对。30 次运行对应 10 道题；同题的三个模型共享问题和初态，部分类别还共享文件模板。",
        "",
        "## 历史全工具基线",
        "",
        "| 执行器 / 协议 | 成功 / 任务 | 实际工具调用 | 工具错误 | 完全重复调用 | 无效动作 | 触及轮数或调用上限的任务 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for label, tasks in old.items():
        totals = Counter()
        for r in tasks.values():
            totals.update({k: r[k] for k in (
                "official_task_success", "tool_calls", "failed_tool_calls",
                "repeated_exact_calls", "invalid_model_actions", "max_step_termination",
            )})
        lines.append("| {} | {}/10 | {} | {} | {} | {} | {} |".format(
            link(label, BASELINES[label], dest), totals["official_task_success"], totals["tool_calls"],
            totals["failed_tool_calls"], totals["repeated_exact_calls"], totals["invalid_model_actions"],
            totals["max_step_termination"],
        ))
    lines += [
        "",
        "1.7B v1 使用 Windows RTX 2060 上的 llama.cpp 模型并通过 SSH 连接，两个 8B 条件使用 DGX 上的 Qwen3-8B。"
        "v1 和 v2 的全工具完成数都为零。两组均出现大量完全重复调用和工具错误，完整菜单仍不足以保障执行。"
        "v2 放宽了一层 JSON 参数解码；v3 改用模型原生工具模板后，成功完成 "
        + "、".join(f"`{task}`" for task, r in v3.items() if r["official_task_success"]) + "。",
        "",
        "v3 的配置为 14 个文件系统工具加 1 个虚拟重检索工具、最多 45 轮、30 次实际调用、3 次重检索、"
        "每轮最多输出 1,024 tokens、上下文 8,192 tokens、模型可见的单次工具结果最多 1,800 字符。"
        "原始任务、工具定义、按任务恢复的初态及官方验证器构成配对比较的依据。"
        "模型、推理后端与分词模板随 API 切换而改变；即使标称预算相同，不同分词器和平台默认推理行为也会改变实际可用上下文及输出。"
        + " " + link("原生 v3 配置", HISTORY / "qwen8b_native_public10_v3/run_config.json", dest)
        + " · " + link("历史协议和执行诊断", PROJECT / "reports/phase3/AGENT_EXECUTION_REPORT.md", dest),
        "",
        "## 控制变量与兼容差异",
        "",
        "PCL 执行器从同一任务的 v3 首轮请求直接复用 system、user 和按原顺序排列的 15 项工具，"
        "按文件 SHA-256 核验初始状态。对每个首轮输入使用旧 Qwen tokenizer 与工具模板重算 Token 数，"
        "与历史记录一致才启动试验。后续按该分词器的预算逐组移除最旧的完整调用/返回批次。"
        "模型看到原有 POSIX 根目录，控制器将根内路径映射到本地隔离副本。"
        "宿主从 Linux 变为 Windows，路径解析、错误消息或目录遍历顺序可能不同。",
        "",
        "**一项影响参数选择的历史限制。** 逐题核查 1.7B v1、8B v2 和原生 v3 的全部 30 份 AllTools 发现记录，每份 14 个文件系统函数中都有 13 个的 "
        "`parameters` 仅含 JSON Schema 版本声明，未列出参数名、类型和必填字段；"
        "余下的 `list_allowed_directories` 本身无需参数。PCL 模型收到的菜单保留了这项缺口。"
        "工具描述仍可用于选择动作；猜错参数会在实际执行时表现为工具错误。"
        "须结合具体错误检查这一解释，不能把所有验证失败归因于 Schema。 "
        + link("输入复用与上下文计算", PROJECT / "scripts/phase3_pcl_reference.py", dest),
    ]
    config_path = run / "run_config.json"
    lines += ["", "## 同题完成矩阵", "",
              "| Phase 3 任务 | DGX 8B 原生 v3 | Qwen4-35B-A3B | DeepSeek-V4-Pro | GLM-5.3 |",
              "|---|---:|---:|---:|---:|"]
    for task in sorted(v3):
        verdicts = [v3[task]["official_task_success"]]
        verdicts.extend(data[(m, task)][1]["official_task_success"] if (m, task) in data else None
                        for m in MODELS)
        lines.append("| " + task + " | " + " | ".join(
            {True: "通过", False: "失败", None: "未判分"}[status] for status in verdicts) + " |")
    if config_path.exists():
        cfg = read_json(config_path)
        lines += ["", f"本次配置的任务并发为 {cell(cfg.get('concurrency'))}，API 请求超时 "
                  f"{cell(cfg.get('api_timeout'))} 秒，每轮瞬时错误最多尝试 {cell(cfg.get('transient_attempt_limit'))} 次，"
                  f"工具调用超时 {cell(cfg.get('server_timeout'))} 秒，验证器超时 {cell(cfg.get('verifier_timeout'))} 秒。"
                  "模型 ID 固定，重试不会重放已执行的工具调用。已完成任务按结果文件跳过，"
                  "中断任务从干净初态另建 attempt；下表的用量与耗时来自计入判分的当次或最后一次尝试，"
                  "不含被替代的旧尝试。 " + link("本次冻结配置", config_path, dest)]
    for amendment_file in sorted(run.glob("longpath_amendment_*.json")):
        retries = read_json(amendment_file)["retries"]
        lines += ["", f"有 {len(retries)} 个模型–任务组合首次在 Windows 解包深层路径时中断，"
                  "这些尝试的模型请求数与工具派发数均为零。保留原始异常轨迹后，使用 Windows 扩展路径重建同一模板，"
                  "重新核验所有文件哈希，再用原模型、模型可见路径和官方验证器补跑。"
                  + " " + link("宿主路径修订与对应任务", amendment_file, dest)]
    lines += ["", "## 每个执行器的停止与失败分布", "",
              "| 模型 | 有结果任务 | 调用 / 失败 / 完全重复 | 格式或无效动作 | API 失败尝试 | 有记录的中止原因 | 决策错误记录 | 单任务耗时中位数（秒） |",
              "|---|---:|---:|---:|---:|---|---|---:|"]
    for model in MODELS:
        rows = [r for (m, _), (_, r) in data.items() if m == model]
        def reported_sum(field):
            values = [count(r[field]) for r in rows if r.get(field) is not None]
            return str(sum(values)) if values else "—"

        stops = Counter(r["stop_reason"] for r in rows if r.get("stop_reason"))
        decisions = Counter(d.get("reason", "未细分") for r in rows for d in r.get("decision_errors", []))
        durations = [r["latency_seconds"] for r in rows if r.get("latency_seconds") is not None]
        lines.append("| " + " | ".join([
            model, str(len(rows)), " / ".join(reported_sum(k) for k in
                                              ("tool_calls", "failed_tool_calls", "repeated_exact_calls")),
            reported_sum("invalid_model_actions"), reported_sum("api_attempt_errors"),
            breakdown(stops), breakdown(decisions), f"{median(durations):.1f}" if durations else "—",
        ]) + " |")
    lines += [
        "", "`model_stopped_with_unmet_task` 表示模型给出最终回答时官方验证仍有未满足项。"
        "控制器遇到无结构化调用的有效文字就会停止；上游达到长度上限也可能触发这条路径。此标签不能单独证明模型主动结束，也不能定位首次错误。",
    ]
    reviewed = [(path, r) for path, r in data.values() if r.get("adjudication")]
    if reviewed:
        lines += ["", "### 官方验证器异常的离线复核", "",
                  f"有 {len(reviewed)} 条结果从“未判分”更正为“验证失败”。在 `file_context/file_splitting` 上，"
                  "官方验证器先明确报告必需的 split 目录缺失，随后遍历同一缺失目录，引发 FileNotFoundError 并以 1 退出。"
                  "运行器起初把带 traceback 的退出统一计作基础设施错误。复核逐项对照初始哈希、最终文件系统、模型/API 终态、"
                  "官方输出和原退出码，只更新任务级 result.json。本报告使用更正后的判分；原始 attempt/outcome.json 和协调器的运行结束快照仍记录原判。 "
                  + link("复核程序", PROJECT / "scripts/phase3_pcl_adjudicate.py", dest),
                  "", "| 模型 | 还原的控制器停止 | 服务端 finish_reason | 原始证据 |",
                  "|---|---|---|---|"]
        for path, row in reviewed:
            evidence = row["adjudication"]
            trace = trace_dir(run, path, row)
            terminal = evidence["controller_terminal_evidence"]
            links = " · ".join(link(label, trace / name, dest) for label, name in (
                ("原判", "outcome.json"), ("官方 stdout", "verifier_stdout.log"),
                ("官方 stderr", "verifier_stderr.log"),
            ))
            lines.append(f"| {row['model']} | {cell(terminal['controller_stop'])} | "
                         f"{cell(terminal['finish_reason'])} | {links} · {link('更正记录', path, dest)} |")
    lines += [
        "", "## 逐任务执行", "",
        "点击任务名打开结果，点击轨迹可查完整请求、原生调用和官方验证。"
        "API 失败尝试可经重试恢复；过程错误与最终是否通过分别统计。"
        "Token 只累计服务端返回的 usage；“+?” 表示至少一次响应缺少 usage，所列为已知部分。",
    ]
    for model in MODELS:
        lines += [
            "", f"### {model}", "",
            "| 任务 | 判定 | 验证器退出码 | 调用 / 工具错误 | 格式或无效动作 | API 失败尝试 | 决策错误记录 | 输入 / 输出 Token | 秒 | 停止 / 失败说明 |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
        for task in v3:
            entry = data.get((model, task))
            if entry is None:
                lines.append(f"| {task} | 待记录 | — | — | — | — | — | — | — | — |")
                continue
            path, row = entry
            outcome = {True: "通过", False: "验证失败", None: "未判分"}[row["official_task_success"]]
            trace = trace_dir(run, path, row)
            reason = " / ".join(cell(row[k]) for k in ("stop_reason", "failure_reason") if row.get(k))
            finding = verifier_finding(trace) if row["official_task_success"] is False else ""
            if finding:
                reason += "。验证器：" + finding
            duration = row.get("latency_seconds")
            lines.append("| " + " | ".join([
                link(task, path, dest) + " · " + link("轨迹", trace, dest), outcome, cell(row.get("verifier_returncode")),
                metric(row, "tool_calls") + " / " + metric(row, "failed_tool_calls"),
                metric(row, "invalid_model_actions"), metric(row, "api_attempt_errors"), metric(row, "decision_errors"),
                metric(row, "prompt_tokens") + " / " + metric(row, "completion_tokens")
                + (" +?" if row.get("usage_missing") else ""),
                f"{duration:.1f}" if duration is not None else "—", reason or "—",
            ]) + " |")
    if len(data) == len(MODELS) * len(v3):
        from phase3_pcl_diagnostics import render_diagnostics
        lines.extend(["", render_diagnostics(run)])
    if qualified:
        ordering = sorted((wins, model) for wins, model in rank if model in qualified)
        wins, lead = ordering[-1]
        recommendation = f"值得开展小规模配对路由对照。优先选 {lead}，它在这十题上通过 {wins} 题，全工具基线留有足够的已成功任务来观察菜单收缩后的损失。"
        if len(ordering) > 1:
            recommendation += " 用 " + "、".join(model for _, model in reversed(ordering[:-1])) + " 复核跨家族结果。"
        recommendation += " 各路由组沿用同一执行器、提示、参数 Schema 和预算，并保留全工具对照。若补齐缺失的参数 Schema，应先为新菜单单独建立全工具基线。"
    elif len(rank) == len(MODELS):
        recommendation = "建议暂缓正式路由对照。三个执行器均完成十题判分，最高完成数为 " + str(max(rank)[0]) + "/10；应先从失败任务的调用和验证器输出定位执行瓶颈。"
    else:
        recommendation = "暂缓选择正式路由对照执行器。当前尚无在完整十题中达到六题成功的实测模型，且面板仍有缺失或未判分的单元；应先解决其记录的中断原因。"
    lines += [
        "", "## 是否推进路由对照", "", recommendation,
        "",
        "这里借用项目后续阶段的 6/10 工程参考线来给出开发建议。该参考线源于另一套开发任务，"
        "不构成本轮的预注册统计检验。本轮只实测 AllTools，无法估计菜单缩减、历史路由或其他策略的因果效果。"
        "失败归因以单次运行的调用、工具反馈和验证器日志为依据。对于只有终态不满足验证的样本，具体错误决策仍属未知。 "
        + link("工程参考线的出处", PROJECT / "reports/phase4/PREREGISTRATION.md", dest),
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not args.run_dir.is_dir():
        parser.error("run_dir must be an existing run directory")
    dest = args.output or args.run_dir / "EXPERIMENT_REPORT.md"
    report = render(args.run_dir, dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
