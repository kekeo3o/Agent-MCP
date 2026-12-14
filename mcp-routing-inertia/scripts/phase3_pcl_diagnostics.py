"""Independently recount final-attempt MCP and API wire logs, without network access."""

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path


MODELS = ("Qwen4-35B-A3B", "DeepSeek-V4-Pro", "GLM-5.3")
USAGE = ("prompt_tokens", "completion_tokens", "total_tokens")
TOOL_ERRORS = (
    (r"invalid arguments?|invalid params|invalid_type|required property|expected.*received", "工具拒绝输入参数"),
    (r"ENOENT|no such file or directory|file not found|directory not found", "文件或目录不存在"),
    (r"EISDIR|illegal operation on a directory", "把目录作为文件操作"),
    (r"ENOTDIR|not a directory", "路径组件不是目录"),
    (r"EEXIST|already exists", "目标已存在"),
    (r"EPERM|EACCES|access denied|permission denied", "操作权限被拒"),
    (r"could not find exact match|could not find edit|oldtext.*not found|edit.*not match", "编辑内容未匹配"),
    (r"too large|exceeds.*limit|size limit", "工具返回大小超限"),
    (r"invalid encoding|unsupported encoding", "不支持的编码"),
)
VERIFIER_ERRORS = (
    (r"(?:file|director(?:y|ies)|folder|path).*?(?:not found|missing|does not exist|not created)"
     r"|missing (?:required )?(?:output )?(?:file|directory|folder)|no such file", "缺少验证器要求的文件或路径"),
    (r"missing.*entr|missing.*name|missing.*key|missing.*line", "必需条目缺失"),
    (r"count|number of|expected \d+.*(?:got|found)|length mismatch", "计数或数量不符"),
    (r"still exists|should (?:no longer|not) exist|not (?:moved|renamed)", "移动或重命名后的状态不符"),
    (r"content|incorrect.*value|mismatch|does not match|should contain", "内容或字段值不符"),
    (r"format|invalid json|parse|header", "输出格式不符"),
)


def records(path):
    if path.is_file():
        with path.open(encoding="utf-8-sig") as fh:
            for line in fh:
                yield json.loads(line)


def get_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def validate_seal(row, folder):
    sealed = get_json(folder / "outcome.json")
    if row == sealed:
        return
    review = row.get("adjudication", {})
    changed = {k for k in set(row) | set(sealed) if row.get(k) != sealed.get(k)}
    if (review.get("rule") != "mcpmark_file_splitting_required_directory_absent_v1"
            or not changed <= {"adjudication", "verifier_returncode", "official_task_success",
                               "failure_reason", "stop_reason", "decision_errors"}
            or row["official_task_success"] is not False or row["verifier_returncode"] != 1):
        raise ValueError("Unexpected change to sealed result")
    hashes = review["trace_sha256"]
    for name in ("outcome.json", "initial_file_hashes.json", "model.jsonl", "turns.jsonl",
                 "verifier_stdout.log", "verifier_stderr.log", "infrastructure_error.log"):
        if hashes.get(name) != hashlib.sha256((folder / name).read_bytes()).hexdigest():
            raise ValueError(f"Changed adjudication evidence: {name}")


def classify(text, rules, fallback):
    return next((label for pattern, label in rules if re.search(pattern, text, re.I | re.S)), fallback)


def tool_finding(text):
    # The filesystem server embeds Zod validation details. Report schema labels only.
    if "invalid arguments" in text.lower() and "[" in text:
        try:
            detail = json.JSONDecoder().raw_decode(text[text.index("["):])[0][0]
        except (ValueError, TypeError, IndexError, KeyError):
            detail = {}
        if isinstance(detail, dict) and detail.get("code") == "invalid_type":
            path = detail.get("path")
            expected = detail.get("expected")
            allowed = {"path", "paths", "source", "destination", "content", "edits", "pattern", "query"}
            if (isinstance(path, list) and path and isinstance(path[0], str) and path[0] in allowed
                    and expected in ("array", "object", "string", "number", "boolean")):
                return f"参数 `{path[0]}` 缺失或类型不符（要求 {expected}）"
    return classify(text, TOOL_ERRORS, "其他工具错误")


def verifier_evidence(folder):
    for name in ("verifier_stdout.log", "verifier_stderr.log"):
        path = folder / name
        if path.is_file():
            for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
                if "❌" in line or re.search(r"^\s*(?:FAIL(?:ED)?|AssertionError|Error)\b", line, re.I):
                    return classify(line, VERIFIER_ERRORS, "验证器指出其他未满足项")
    return "验证器返回失败，未识别到具体提示"


def inspect_trial(row, folder, cap):
    stats, tool_errors = Counter(), Counter()
    checks = {}
    # Compare tool dispatch arguments and their order at two independent log sites.
    issued = [
        (r["tool"].removeprefix("filesystem__"), r["wire_arguments"])
        for r in records(folder / "dispatch.jsonl")
    ]
    wire_calls = []
    pending = set()
    for item in records(folder / "mcp_wire.jsonl"):
        msg = item.get("message", {})
        if not isinstance(msg, dict):
            continue
        if item["direction"] == "client_to_server" and msg.get("method") == "tools/call":
            pending.add(msg["id"])
            wire_calls.append((msg["params"]["name"], msg["params"]["arguments"]))
        elif item["direction"] == "server_to_client" and msg.get("id") in pending:
            pending.remove(msg["id"])
            if "error" in msg:
                stats["wire_rpc_errors"] += 1
            elif msg.get("result", {}).get("isError"):
                stats["wire_tool_errors"] += 1
    stats.update(wire_dispatches=len(wire_calls), wire_pending=len(pending))
    checks["MCP 派发顺序及参数"] = issued == wire_calls
    checks["工具调用数"] = len(wire_calls) == row["tool_calls"]
    checks["工具错误数"] = stats["wire_tool_errors"] == row["failed_tool_calls"]
    for event in records(folder / "actions.jsonl"):
        if event["event"] == "tool_execution_error":
            result = event["actual_mcp_result"]
            text = "\n".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")
            tool_errors[tool_finding(text)] += 1
        marker = " [observation clipped] "
        shown = event.get("shown", "")
        if cap is not None and len(shown) == 2 * (cap // 2) + len(marker) and shown[cap//2:].startswith(marker):
            stats["clipped_observations"] += 1
    checks["工具错误日志封存"] = sum(tool_errors.values()) == stats["wire_tool_errors"]
    for turn in records(folder / "turns.jsonl"):
        stats["history_dropped_turns"] += int(turn["dropped_batches"] > 0)
    stats["trials_with_drops"] = int(stats["history_dropped_turns"] > 0)
    stats["trials_with_clips"] = int(stats["clipped_observations"] > 0)

    last_finish = None
    sent, replied = set(), set()
    equal_usage = True
    for event in records(folder / "model.jsonl"):
        key = (event["turn"], event["attempt"])
        if event["event"] == "request":
            sent.add(key)
            stats["retry_requests"] += int(event["attempt"] > 1)
            continue
        if event["event"] != "response":
            continue
        replied.add(key)
        raw = event.get("raw_response")
        body = raw if isinstance(raw, dict) else {}
        usage = body.get("usage") or {}
        equal_usage &= usage == (event.get("usage") or {})
        stats["api_attempt_errors"] += int(bool(event["error"]))
        stats["usage_missing"] += int(not usage)
        stats["usage_partial"] += int(bool(usage) and any(usage.get(k) is None for k in USAGE))
        for k in USAGE:
            stats[k] += usage.get(k) or 0
        if event["error"]:
            continue
        stats["model_generations"] += 1
        choice = body["choices"][0]
        reason = choice.get("finish_reason")
        calls = bool(choice["message"].get("tool_calls"))
        last_finish = reason, calls
        if reason == "length":
            stats["length_responses"] += 1
            if not calls and not (choice["message"].get("content") or "").strip():
                stats["length_no_visible_action"] += 1
        if not calls:
            stats["no_calls_" + str(reason)] += 1
    stats["ended_length"] = int(row["stop_reason"] == "model_final" and last_finish == ("length", False))
    stats["ended_stop"] = int(row["stop_reason"] == "model_final" and last_finish == ("stop", False))
    checks["API 收发尝试配对"] = sent == replied
    checks["模型轮数及 API 错误、缺量计数"] = all(
        stats[k] == row[k] for k in ("model_generations", "api_attempt_errors", "usage_missing"))
    checks["三项 Token 与原始 usage"] = equal_usage and all(stats[k] == row[k] for k in USAGE)
    return stats, tool_errors, [k for k, passed in checks.items() if not passed]


def breakdown(counter):
    return "、".join(f"{kind} × {n}" for kind, n in counter.most_common()) or "无"


def render_diagnostics(run_dir, *, require_complete=True):
    run = Path(run_dir).resolve()
    config = get_json(run / "run_config.json")
    by_model = {m: Counter() for m in MODELS}
    errors = {m: Counter() for m in MODELS}
    evidence = {m: Counter() for m in MODELS}
    discrepancies = Counter()
    pattern = []
    expected_tasks = set(config["reference_sha256"])
    for model in MODELS:
        seen = set()
        for final in sorted((run / model).glob("*/result.json")):
            row = get_json(final)
            task = row["task_id"]
            if row["model"] != model or task in seen or task not in expected_tasks:
                raise ValueError("Unexpected or duplicate trial identity")
            seen.add(task)
            folder = final.parent / f"attempt_{row['attempt']:03}"
            if (run / row["trace"]).resolve() != folder.resolve():
                raise ValueError("Final pointer does not match sealed attempt")
            validate_seal(row, folder)
            if row["official_task_success"] is False:
                evidence[model][verifier_evidence(folder)] += 1
            metrics, tool_errors, failed_checks = inspect_trial(row, folder, config["budget"]["observation_chars"])
            by_model[model].update(metrics)
            by_model[model]["trials"] += 1
            errors[model].update(tool_errors)
            discrepancies.update(failed_checks)
            if task == "file_context/pattern_matching":
                writes = [str(a["turn"] + 1) for a in records(folder / "actions.jsonl")
                          if a["event"] == "tool_completed" and a.get("tool") in
                          ("filesystem__write_file", "filesystem__edit_file")]
                initial = get_json(folder / "initial_file_hashes.json")
                root = folder / "sandbox/file_context"
                intact = all((root / name).is_file() and hashlib.sha256((root / name).read_bytes()).hexdigest() == h
                             for name, h in initial.items())
                outcome = {True: "通过", False: "未通过", None: "未判分"}[row["official_task_success"]]
                pattern.append(f"| {model} | {row['model_generations']} | {', '.join(writes) or '无'} | "
                               f"{'有' if (root / 'answer.txt').is_file() else '无'} | "
                               f"{'一致' if intact else '发生变更'} | {row['stop_reason']} | {outcome} |")
        if require_complete and (len(expected_tasks) != 10 or seen != expected_tasks):
            raise ValueError(f"Expected ten final attempts for {model}, found {len(seen)}")
    lines = [
        "## 轨迹复核与失败证据", "",
        "每个任务按最终 result.json 指向的 attempt 计一次。"
        "以下工具派发由 MCP JSON-RPC 的 tools/call 独立重计，Token 从服务端原始响应的 usage 重计。", "",
        "| 模型 | 任务 | MCP 派发 / 工具报错 | 输入 / 输出 / 总 Token | API 重试 / 失败尝试 | usage 缺失 / 不完整 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for model, s in by_model.items():
        lines.append(f"| {model} | {s['trials']} | {s['wire_dispatches']} / {s['wire_tool_errors']} | "
                     f"{s['prompt_tokens']:,} / {s['completion_tokens']:,} / {s['total_tokens']:,} | "
                     f"{s['retry_requests']} / {s['api_attempt_errors']} | {s['usage_missing']} / {s['usage_partial']} |")
    lines += ["", "交叉核对发现差异（按任务计）：" + breakdown(discrepancies) + "。" if discrepancies else
              "各最终记录的工具派发顺序和参数、工具错误数、模型生成轮数、API 错误与用量汇总均与对应原始日志一致。",
              "", "| 模型 | length 响应 | 无工具调用响应 length / stop | 因无调用结束的任务 length / stop | 观测裁剪次数 / 涉及任务 | 删减历史的模型轮次 / 涉及任务 |",
              "|---|---:|---:|---:|---:|---:|"]
    for model, s in by_model.items():
        lines.append(f"| {model} | {s['length_responses']} | {s['no_calls_length']} / {s['no_calls_stop']} | "
                     f"{s['ended_length']} / {s['ended_stop']} | {s['clipped_observations']} / {s['trials_with_clips']} | "
                     f"{s['history_dropped_turns']} / {s['trials_with_drops']} |")
    lines += ["", "其中，达到长度上限且没有可见答复或原生调用的响应次数为 "
              + "、".join(f"{m} {s['length_no_visible_action']} 次" for m, s in by_model.items()) + "。"
              "本轮对空答复且无调用的批次记录格式错误并给一次原协议反馈后进入下一轮，仍受 45 轮总预算约束。"
              "历史 v3 在本地模板关闭 thinking；本轮网关使用各端点的默认推理设置，共享 1,024 Token 输出上限。"]
    lines += ["", "length 指服务端标记输出达到长度上限。只有控制器以 model_final 退出的任务才计入第三项。"
              "1,800 字符限制作用于回传的单条工具观测；8,192 Token 限制会按完整交互组裁掉过往历史。"
              "一个任务可有多轮裁剪，原始任务和落盘轨迹均保留。", "",
              "| 模型 | 工具返回的错误类别（次数） | 最终验证失败的首项提示（任务数） |", "|---|---|---|"]
    for model in MODELS:
        lines.append(f"| {model} | {breakdown(errors[model])} | {breakdown(evidence[model])} |")
    if len(pattern) == len(MODELS):
        lines += ["", "### 同题对照：公共子串匹配", "",
                  "官方验证器检查最终 answer.txt 的文件名集合。下表将写入动作、原输入文件哈希和控制器停止原因与这一独立终态判分对照。",
                  "", "| 模型 | 模型轮数 | 写入或编辑成功的轮次（从 1 计） | answer.txt | 原有文件哈希 | 停止原因 | 官方判分 |",
                  "|---|---:|---|---|---|---|---|", *pattern]
    lines += ["", "错误类别只从实际工具错误响应提取。验证器按每个失败任务的第一条明确失败提示归类。"
              "同一次工具错误可能被后续动作纠正，终态差异本身不能定位首次错误决策。"]
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    print(render_diagnostics(parser.parse_args().run_dir))
