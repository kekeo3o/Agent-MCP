"""Small, explicitly authorized PCL Chat Completions compatibility probe."""

import argparse
import hashlib
import json
import os
import platform
import re
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

import httpx
import openai
from dotenv import dotenv_values
from openai import OpenAI

from .probe import PROMPT_VERSION, probe_model


HERE = Path(__file__).resolve().parent
BASE_URL = "https://llmapi.pcl.ac.cn/v1"
REPRESENTATIVES = (
    "DeepSeek-V4-Pro", "Qwen4-35B-A3B", "Kimi-K3.1-Pro", "GLM-5.3", "Sage-S2.1-Flash",
)


def family(model_id):
    for prefix, label in (
        ("deepseek", "DeepSeek"), ("qwen", "Qwen"), ("kimi", "Kimi"), ("glm", "GLM"),
        ("sage", "Sage"), ("pcnl", "PCNL"), ("bge", "BGE"), ("paddleocr", "PaddleOCR"),
        ("whisper", "Whisper"),
    ):
        if model_id.casefold().startswith(prefix):
            return label
    return "Other"


def save(path, data, key):
    # Responses and error bodies are remote input. Never persist a credential echo.
    payload = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)
    payload = payload.replace(key, "[REDACTED]")
    payload = re.sub(r"sk-[\w-]{16,}", "[REDACTED]", payload)
    pending = path.with_suffix(".tmp")
    pending.write_text(payload + "\n", encoding="utf-8")
    pending.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-real", action="store_true", help="authorize live API calls")
    parser.add_argument("--catalog-only", action="store_true")
    parser.add_argument("--models", nargs="+", default=REPRESENTATIVES, metavar="MODEL_ID")
    args = parser.parse_args()
    if not args.allow_real:
        parser.error("live access requires --allow-real; use pytest for offline tests")
    if len(args.models) > 5 or len(set(args.models)) != len(args.models):
        parser.error("select up to five distinct models per run")
    key = os.getenv("PCL_API_KEY") or dotenv_values(HERE / ".env", interpolate=False).get("PCL_API_KEY")
    if not key:
        parser.error("set PCL_API_KEY in the environment or api_test/.env")

    started = datetime.now(timezone.utc)
    output = HERE / "runs" / started.strftime("%Y%m%dT%H%M%S%fZ")
    output.mkdir(parents=True)
    source_files = [HERE / "run.py", HERE / "probe.py", HERE.parent / "requirements.lock.txt"]
    metadata = {
        "real_api": True, "base_url": BASE_URL, "started_utc": started.isoformat(),
        "python": platform.python_version(), "openai": openai.__version__, "httpx": httpx.__version__,
        "timeout_seconds": 120, "max_retries": 0, "trust_env": False,
        "follow_redirects": False, "prompt_version": PROMPT_VERSION, "seed": None,
        "requested_models": [] if args.catalog_only else list(args.models),
        "sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files},
    }
    save(output / "run.json", metadata, key)
    print(output.relative_to(HERE), flush=True)
    with OpenAI(
        api_key=key, base_url=BASE_URL, max_retries=0, timeout=120,
        http_client=httpx.Client(trust_env=False, follow_redirects=False, timeout=120),
    ) as client:
        before = perf_counter()
        try:
            response = client.models.with_raw_response.list()
            latency = round((perf_counter() - before) * 1000, 1)
            page = response.parse()
            body = response.http_response.json()
            if page.has_next_page() or body.get("has_more") or body.get("next"):
                raise ValueError("gateway returned a paginated model catalog")
            ids = [item.id for item in page.data]
            catalog = {
                "http_status": response.status_code, "latency_ms": latency, "response": body,
                "families": {f: [m for m in ids if family(m) == f] for f in sorted({family(m) for m in ids})},
            }
        except (openai.OpenAIError, ValueError, AttributeError, TypeError) as exc:
            save(output / "catalog.json", {
                "http_status": getattr(exc, "status_code", None),
                "latency_ms": round((perf_counter() - before) * 1000, 1),
                "error": str(exc), "error_type": type(exc).__name__,
            }, key)
            return 1
        save(output / "catalog.json", catalog, key)
        if args.catalog_only:
            return 0
        for idx, model in enumerate(args.models, 1):
            if model in ids:
                row = probe_model(client, model, max_tokens=1024)
            else:
                row = {"model": model, "error": "absent_from_catalog", "stages": {}}
            save(output / f"model_{idx:02}.json", row, key)
            print(idx, "stages recorded:", ", ".join(row["stages"]), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
