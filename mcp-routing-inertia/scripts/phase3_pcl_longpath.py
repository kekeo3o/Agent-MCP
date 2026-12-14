"""Recover Phase 3 trials whose Windows fixture extraction failed before inference."""
import argparse
import ast
import asyncio
import json
import os
import re
import sys
import zipfile
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

import phase3_pcl_alltools as original
import phase3_pcl_assets as assets
from phase3_pcl_api import MODELS, make_client
from phase3_pcl_reference import (
    BUDGET, PROJECT, TOKENIZER, ContextBudget, digest, fingerprint, references,
)

ORIGINAL_PREPARE = assets.prepare
ORIGINAL_VERIFY = original.verify
ORIGINAL_ASSET_MANIFEST = assets.assets_manifest
PREFIX = "\\\\?\\"


def extended(path):
    """Use Win32's extended-length spelling of the same local drive path."""
    path = Path(path).resolve()
    if os.name != "nt" or not re.fullmatch(r"[A-Za-z]:", path.drive):
        raise ValueError("Expected an absolute Windows local-drive path")
    return Path(PREFIX + str(path))


@lru_cache(maxsize=6)
def longest_member(category):
    with zipfile.ZipFile(assets.TEMPLATES / f"{category}.zip") as archive:
        return max(len(n.rstrip("/")) for n in archive.namelist() if n.startswith(category + "/"))


def needs_long_names(task, sandbox):
    # Legacy Win32 needs room to append a short filename when creating a directory.
    return os.name == "nt" and len(str(Path(sandbox).resolve())) + 1 + longest_member(task.parent.name) >= 248


def prepare(task, sandbox):
    if not needs_long_names(task, sandbox):
        return ORIGINAL_PREPARE(task, sandbox)
    allowed, hashes = ORIGINAL_PREPARE(task, extended(sandbox))
    # Keep normal local paths at the Node and model-observation boundaries.
    return Path(str(allowed).removeprefix(PREFIX)), hashes


def verify(task, allowed, folder):
    root = extended(allowed) if needs_long_names(task, allowed.parent) else allowed
    return ORIGINAL_VERIFY(task, root, folder)


def launcher_manifest():
    return {**ORIGINAL_ASSET_MANIFEST(), "windows_path_launcher": {
        "sha256": digest(Path(__file__)),
        "method": "Use extended local-drive paths for extraction, hashing and verification only "
                  "if any fixture member would reach 248 path characters. Keep normal paths in Node.",
    }}


async def new_run():
    """Use the original controller and freeze this path adapter in its resume guard."""
    with (patch.object(assets, "prepare", prepare), patch.object(original, "verify", verify),
          patch.object(assets, "assets_manifest", launcher_manifest)):
        await original.main()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def missing_long_archive_directory(row, folder):
    """Windows may return PATH_NOT_FOUND for mkdir over MAX_PATH despite a valid parent."""
    message = row.get("failure_reason") or ""
    if not message.startswith("[WinError 3]"):
        return False
    try:
        path = Path(ast.literal_eval(message.split(": ", 1)[1]))
        member = path.relative_to((folder / "sandbox").resolve()).as_posix()
        category = row["task_id"].split("/")[0]
        if (len(str(path)) < 260 or not extended(path.parent).is_dir()
                or not member.startswith(category + "/") or category not in assets.ARCHIVE_SHA):
            return False
        with zipfile.ZipFile(assets.TEMPLATES / (category + ".zip")) as archive:
            return archive.getinfo(member + "/").is_dir()
    except (KeyError, IndexError, ValueError, SyntaxError, OSError):
        return False


def eligible(row, parent):
    if not (row["stop_reason"] == "infrastructure_error"
            and row["official_task_success"] is None
            and row["model_generations"] == 0 and row["tool_calls"] == 0):
        return False
    trace = parent / f"attempt_{row['attempt']:03}" / "infrastructure_error.log"
    if not trace.is_file():
        return False
    error = trace.read_text(encoding="utf-8")
    if "z.extract(entry, sandbox)" not in error:
        return False
    if "[WinError 206]" not in error and not missing_long_archive_directory(row, trace.parent):
        return False
    # A later interrupted recovery may already have sent a paid request.
    for attempts in ("attempt_*/model.jsonl", "attempt_*/dispatch.jsonl"):
        if any(p.stat().st_size for p in parent.glob(attempts)):
            return False
    return True


def check_frozen(manifest, refs):
    src = Path(__file__).resolve().parent
    inputs = [src / f"phase3_pcl_{n}.py" for n in ("alltools", "api", "assets", "reference")]
    inputs += [src / "phase3_remote_agent_native_v3.py", PROJECT.parent / "requirements.lock.txt",
               TOKENIZER / "tokenizer.json", TOKENIZER / "tokenizer_config.json"]
    if (manifest["source_sha256"] != {p.name: digest(p) for p in inputs}
            or manifest["reference_sha256"] != {k: fingerprint(v) for k, v in refs.items()}
            or manifest["assets"] != assets.assets_manifest() or manifest["budget"] != BUDGET
            or manifest["models"] != list(MODELS) or manifest["conditions"] != ["all_tools"]):
        raise ValueError("Original experiment inputs differ from frozen manifest")


async def recover(output):
    with original.coordinator_lock(output / ".run.lock"):
        original_completion = read(output / "completion.json")
        refs = references()
        manifest = read(output / "run_config.json")
        check_frozen(manifest, refs)
        paths = {(model, task): output / model / ref["trial_id"]
                 for task, ref in refs.items() for model in MODELS}
        if original_completion["trials"] != len(paths):
            raise RuntimeError("Original coordinator has not completed all scheduled trials")
        selected = [pair for pair, parent in paths.items() if eligible(read(parent / "result.json"), parent)]
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        amendment = {
            "time_utc": stamp, "script_sha256": digest(Path(__file__)),
            "original_manifest_sha256": digest(output / "run_config.json"),
            "original_completion_sha256": digest(output / "completion.json"),
            "method": "Use the Windows extended local-drive path only for fixture extraction, "
                      "hashing and verification. Node receives its original local path. Model-visible "
                      "POSIX paths and the frozen runtime, schemas, budget and verifier are reused.",
            "selection": "Only premature ZIP extraction failure with WinError 206 or WinError 3 for "
                         "a pinned archive directory at least 260 characters long with an existing "
                         "parent. Every attempt must have zero model requests and dispatches.",
            "retries": [{"model": m, "task_id": t, "previous_outcome_sha256":
                         digest(paths[(m, t)] / "result.json")} for m, t in selected],
        }
        if selected:
            runtime, budget = assets.runtime(), ContextBudget()
            sem = asyncio.Semaphore(manifest["concurrency"])
            async with make_client() as client:
                original.write_json(output / f"longpath_amendment_{stamp}.json", amendment)
                async def run(model, task):
                    async with sem:
                        return await original.one_trial(assets.EASY / task, model, refs[task], output,
                                                        runtime, budget, client, retry_errors=True)
                with patch.object(assets, "prepare", prepare), patch.object(original, "verify", verify):
                    await asyncio.gather(*(run(m, t) for m, t in selected))
        rows = [read(p / "result.json") for p in paths.values()]
        summary = {
            "trials": len(rows), "scored": sum(r["official_task_success"] is not None for r in rows),
            "successes": sum(r["official_task_success"] is True for r in rows),
            "attempts": sum(len(list(p.glob("attempt_*"))) for p in paths.values()),
            "amendments": sorted(p.name for p in output.glob("longpath_amendment_*.json")),
            "finished_utc": datetime.now(timezone.utc).isoformat(),
        }
        original.write_json(output / "final_completion.json", summary)
        print(json.dumps(summary))


def main():
    if sys.argv[1:2] == ["run"]:
        del sys.argv[1]
        asyncio.run(new_run())
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--allow-real", action="store_true")
    args = parser.parse_args()
    if not args.allow_real or not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", args.name):
        parser.error("Provide --allow-real and the original run name")
    asyncio.run(recover(PROJECT / "results/phase3/pcl_alltools" / args.name))


if __name__ == "__main__":
    main()
