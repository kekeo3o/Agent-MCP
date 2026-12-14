"""Fixed native protocol checks. No agent loop or benchmark scoring."""
import argparse
import hashlib
import json
import re
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic

import httpx
import openai
from private_config import pcl_key

ROOT = Path(__file__).resolve().parents[1]


def fixture_tool(name, arg):
    return {"type": "function", "function": {
        "name": name, "description": "Look up a value in a fictional test fixture.",
        "parameters": {"type": "object", "properties": {arg: {"type": "string"}},
                       "required": [arg], "additionalProperties": False}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-real", action="store_true")
    parser.add_argument("--catalog-only", action="store_true")
    parser.add_argument("--config", type=Path, default=ROOT / "configs/pcl.json")
    args = parser.parse_args()
    if not args.allow_real:
        parser.error("Live requests require --allow-real")
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    if cfg["base_url"] != "https://llmapi.pcl.ac.cn/v1":
        parser.error("This credential is scoped to the PCL HTTPS endpoint")
    key = pcl_key()
    out = ROOT / "evidence" / datetime.now(timezone.utc).strftime("api-%Y%m%dT%H%M%S%fZ")
    out.mkdir(parents=True)

    def save(name, data):
        raw = json.dumps(data, ensure_ascii=False, indent=2).replace(key, "[REDACTED]")
        (out / name).write_text(re.sub(r"sk-[A-Za-z0-9_-]{12,}", "[REDACTED]", raw), encoding="utf-8")

    save("config.json", {**cfg, "python": sys.version, "openai": openai.__version__,
                         "httpx": httpx.__version__, "seed": None, "trust_env": False,
                         "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    rows = []
    with openai.OpenAI(api_key=key, base_url=cfg["base_url"], max_retries=cfg["max_retries"],
            http_client=httpx.Client(trust_env=False, follow_redirects=False),
            timeout=cfg["timeout_seconds"]) as client:
        try:
            page = client.models.with_raw_response.list()
        except openai.OpenAIError as exc:
            save("catalog.json", {"error": str(exc), "error_type": type(exc).__name__,
                                  "status": getattr(exc, "status_code", None)})
            return 1
        catalog = page.http_response.json()
        save("catalog.json", {"status": page.status_code, "body": catalog})
        if page.parse().has_next_page() or catalog.get("has_more") or catalog.get("next"):
            raise RuntimeError("Paged catalog requires follow-up")
        ids = {m["id"] for m in catalog["data"]}
        print(out.name, "catalog size", len(ids), flush=True)
        if args.catalog_only:
            return
        for model in cfg["models"]:
            if model not in ids:
                rows.append({"model": model, "error": "absent_from_catalog"})
                save("summary.json", rows)
                continue
            for case in ("chat", "single", "sequential", "parallel"):
                trace = []
                sid = secrets.token_hex(4)
                codes = dict(A=secrets.token_hex(4), B=secrets.token_hex(4))
                tools = [fixture_tool("get_code", "id")]
                expected = [[("get_code", {"id": "A"}, codes["A"])]]
                prompt = "Call get_code for A. Reply with its code."
                answers = [codes["A"]]
                if case == "chat":
                    prompt, tools, expected, answers = "What is 8 times 7? Reply with the number only.", [], [], ["56"]
                elif case == "sequential":
                    tools = [fixture_tool("find_id", "label"), *tools]
                    prompt = "Call find_id for label Red. Then call get_code for the returned id. Reply with its code."
                    expected = [[("find_id", {"label": "Red"}, sid)], [("get_code", {"id": sid}, codes["A"])]]
                elif case == "parallel":
                    prompt = "Look up A and B by making two calls to get_code in one assistant turn. Report both codes."
                    expected[0].append(("get_code", {"id": "B"}, codes["B"]))
                    answers.append(codes["B"])
                messages = [{"role": "user", "content": prompt}]
                ok = False
                error = None
                try:
                    for turn in range(len(expected) + 1):
                        payload = {"model": model, "messages": list(messages), "max_tokens": cfg["max_tokens"], "stream": False}
                        if tools:
                            payload["tools"] = tools
                        if case == "parallel":
                            payload["parallel_tool_calls"] = True
                        before = monotonic()
                        event = {"request": payload}
                        trace.append(event)
                        try:
                            raw = client.chat.completions.with_raw_response.create(**payload)
                            event.update(status=raw.status_code, response=raw.http_response.json())
                        except openai.APIStatusError as exc:
                            event.update(status=exc.status_code, error_body=exc.response.text)
                            raise
                        finally:
                            event["seconds"] = round(monotonic() - before, 3)
                        choice = event["response"]["choices"][0]
                        msg = choice["message"]
                        calls = msg.get("tool_calls") or []
                        if turn == len(expected):
                            content = msg.get("content") or ""
                            ok = (not calls and choice["finish_reason"] == "stop"
                                  and all(re.search(r"\b" + re.escape(ans) + r"\b", content) for ans in answers))
                            if not ok:
                                error = "missing grounded answer or stop"
                            break
                        pending = list(expected[turn])
                        if len(calls) != len(pending) or len({c["id"] for c in calls}) != len(calls):
                            raise ValueError("Unexpected call count or duplicate ids")
                        messages.append({k: msg[k] for k in ("role", "content", "tool_calls", "reasoning_content") if k in msg})
                        for call in calls:
                            fn = call["function"]
                            params = json.loads(fn["arguments"])
                            match = next((r for r in pending if r[:2] == (fn["name"], params)), None)
                            if not match or call.get("type") != "function" or not call["id"]:
                                raise ValueError("Unexpected call name, type, id or arguments")
                            pending.remove(match)
                            field = "id" if fn["name"] == "find_id" else "code"
                            messages.append({"role": "tool", "tool_call_id": call["id"],
                                             "content": json.dumps({field: match[2]})})
                except (openai.OpenAIError, ValueError, TypeError, KeyError, IndexError) as exc:
                    error = f"{type(exc).__name__}: {exc}"
                row = {"model": model, "case": case, "passed": ok, "error": error,
                       "requests": len(trace), "seconds": round(sum(t["seconds"] for t in trace), 3)}
                filename = f"case-{len(rows)+1:02d}.json"
                save(filename, {**row, "trace": trace})
                rows.append({**row, "file": filename})
                save("summary.json", rows)
                print(model, case, ok, flush=True)
    return int(any(not row.get("passed") for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
