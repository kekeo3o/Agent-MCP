"""Frozen cases extended by 18 new pairs. Invoke separately per model."""
import argparse
import asyncio
import json
from pathlib import Path
import random
import subprocess
import sys

import httpx

from .. import design, run
from .verify_all import MODELS, load_cases

HERE = Path(__file__).resolve().parent
RUNS = HERE / "runs"


def dataset():
    rows = design.snapshot()
    ids = random.Random(design.SEED).sample(range(10, 100), 48)
    for domain, name in enumerate(["email", "calendar", "ticket"]):
        sources = json.loads((HERE / (name + ".json")).read_bytes())
        assert len(sources) == 12 and all(s["domain"] == name for s in sources)
        for j in range(6):
            ix = 12 + domain*12 + j*2
            code = "ECT"[domain] + str(j+3)
            for r in design.pair(domain*2 + j%2, sources[2*j:2*j+2], [f"D{x}" for x in ids[ix:ix+2]]):
                r.update(id=code+"-"+r["condition"], task=code)
                rows.append(r)
    assert len({i for row in rows for i in row["sources"].values()}) == 48
    path = HERE / "cases.jsonl"
    if not path.exists():
        path.write_bytes("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows).encode())
    assert load_cases() == rows
    return rows


def plan(tag, extra):
    rows = dataset()[36 if tag == "ds" else 0:]
    for i in range(extra):
        folder = RUNS / (tag if i == 0 else f"{tag}-E{i}")
        rows = [r for r in rows if json.loads((folder/(r["id"]+".json")).read_bytes())["error"]]
    if not rows:
        raise ValueError("Nothing left to run")
    random.Random(design.SEED).shuffle(rows)
    return rows


async def collect(args, rows):
    tag = args.model
    label = tag if not args.supplement else f"{tag}-E{args.supplement}"
    # One process per model. Only the model identifier differs between requests.
    run.PARAMS = dict(run.PARAMS, model=MODELS[tag])
    out = RUNS / label
    meta = run.manifest(rows, label, args.workers)
    git = run.ROOT / ".bootstrap/mingit/cmd/git.exe"
    files = [HERE/name for name in ("calendar.json","ticket.json","email.json","cases.jsonl",
             "batch.py","email.py","extra.py","PLAN.md","verify_all.py")]
    if meta["source_status"] or subprocess.check_output(
            [git if git.exists() else "git", "status","--porcelain","--",*map(str, files)], cwd=run.ROOT):
        raise ValueError("Unfrozen sources")
    meta["sha256"].update({p.relative_to(run.ROOT).as_posix():run.sha(p) for p in files})
    sys.path.insert(0, str(run.HELPER.parent))
    from private_config import pcl_key
    key = pcl_key()
    out.mkdir(parents=True, exist_ok=False)
    run.save(out / "manifest.json", meta, key)
    semaphore = asyncio.Semaphore(args.workers)
    errors = []
    async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=run.TIMEOUT,
                                 headers={"Authorization":"Bearer " + key}) as client:
        async def execute(row):
            async with semaphore:
                if any(e in {"http_401","http_402","http_403","http_429"} for e in errors):
                    return
                trace = await run.trial(row, client)
                run.save(out / (row["id"] + ".json"), trace, key)
                if trace["error"]:
                    errors.append(trace["error"])
                print(label, row["id"], trace["stop"], len(trace["api"]), flush=True)
        await asyncio.gather(*(execute(r) for r in rows))
    if errors:
        raise SystemExit(f"Review errors (no automatic retry): {len(errors)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, choices=MODELS)
    parser.add_argument("--workers", type=int, default=4, choices=range(1,7))
    parser.add_argument("--allow-real", action="store_true")
    parser.add_argument("--supplement", type=int, default=0, choices=(0,1,2))
    args = parser.parse_args()
    rows = plan(args.model, args.supplement)
    if args.allow_real:
        asyncio.run(collect(args, rows))
    else:
        print("Offline checks only", args.model, len(rows))
