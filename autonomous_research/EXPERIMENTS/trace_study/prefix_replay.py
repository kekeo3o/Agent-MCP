"""Replay only the single artifact read by each reviewed, fixed upstream verifier."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
import functools
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import posixpath
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import httpx

from trace_audit import ARCHIVE, HERE, ROOT, sha

REV = "e50578f0ab904d8e6a7c576c387c1e76ae482c89"
DATA = "https://huggingface.co/datasets/Jakumetsu/mcpmark-trajectory-log/resolve/" + REV + "/mcpmark-v1-0905/"
UP = ROOT / "mcp-universe-lab/upstream/mcpuniverse/evaluator/mcpmark/filesystem"
TARGETS = {
    "desktop__music_report":"music/music_analysis_report.txt",
    "desktop_template__budget_computation":"total_budget.txt",
    "legal_document__solution_tracing":"tracing.csv",
    "student_database__duplicate_name":"namesake.txt",
    "threestudio__requirements_completion":"requirements.txt",
}
MODELS = ["claude-opus-4-1","gpt-4-1","gemini-2-5-pro"]
RAW = HERE / "raw"


def fetch(url, path):
    if not path.exists():
        response = httpx.get(url,timeout=45,follow_redirects=True)
        response.raise_for_status()
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(response.content)


def source_paths(model,task):
    if model == MODELS[0]:
        return ARCHIVE / task / "messages.json", ARCHIVE / task / "meta.json"
    return tuple(RAW/model/task/name for name in ["messages.json","meta.json"])


def collect():
    jobs=[]
    for task in TARGETS:
        cat=task.split("__")[0]
        for model in MODELS[1:]:
            for path in source_paths(model,task):
                jobs.append((f"{DATA}{model}__filesystem/run-1/{task}/{path.name}",path))
        if cat != "threestudio":
            jobs.append((f"https://storage.mcpmark.ai/filesystem/{cat}.zip",RAW/(cat+".zip")))
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda args:fetch(*args),jobs))


@functools.cache
def initial(task):
    cat=task.split("__")[0]
    p=RAW/(cat+".zip") if cat!="threestudio" else ROOT/"mcp-universe-lab/cache/threestudio.zip"
    with ZipFile(p) as z:
        target=f"{cat}/{TARGETS[task]}"
        assert any(s.startswith(cat+"/") for s in z.namelist())
        return z.read(target) if target in z.namelist() else None, sha(p)


def text_result(raw):
    if isinstance(raw,str):
        try: result=json.loads(raw)
        except ValueError:return raw
    else:result=raw
    if isinstance(result,dict) and "text" in result:
        text=result["text"]
        if isinstance(text,str) and text.startswith('{"meta":') and '"structuredContent"' in text:
            return text_result(text)
        return text
    if isinstance(result,dict) and "content" in result:
        return text_result(result["content"])
    if isinstance(result,list):
        return "\n".join(text_result(block) for block in result)
    return raw if isinstance(raw,str) else ""


def audit(model,task,original_scores=None):
    msgs,meta_file=source_paths(model,task)
    meta=json.loads(meta_file.read_bytes())
    msgs_data=json.loads(msgs.read_bytes())
    outs={m["call_id"]:text_result(m["output"]) for m in msgs_data if m.get("type")=="function_call_output"}
    calls=[m for m in msgs_data if m.get("type")=="function_call"]
    path=UP / Path(*task.split("__")) / "verify.py"
    spec=importlib.util.spec_from_file_location("fixed_verifier",path)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    base_data,archive_sha=initial(task)
    row=dict(task=task,model=model,published=meta["execution_result"]["success"],messages_sha256=sha(msgs),
             meta_sha256=sha(meta_file),fixture_sha256=archive_sha,verifier_sha256=sha(path),total_calls=len(calls))
    roots=[o.split("Allowed directories:",1)[1].strip() for o in outs.values() if o.startswith("Allowed directories:")]
    mut_names={"move_file","write_file","edit_file","create_directory"}
    if not roots and not any(c["name"] in mut_names for c in calls):
        roots=["/"]  # No state-changing command; no path resolution takes place.
    if not roots or len(set(roots))!=1 or "\n" in roots[0]:
        return dict(row,excluded="cannot identify unique filesystem root")
    root=roots[0].rstrip("/")
    def relative(s):
        full=posixpath.normpath(posixpath.join(root,s or ""))
        return posixpath.relpath(full,root)
    with TemporaryDirectory() as d:
        folder=Path(d)
        dest=folder/TARGETS[task]
        dest.parent.mkdir(parents=True,exist_ok=True)
        if base_data is not None:
            dest.write_bytes(base_data)
        def score():
            with redirect_stdout(io.StringIO()):
                ok,reason=mod.verify(folder)
            if original_scores is not None:
                native = (ROOT / "mcp-universe-lab/upstream/third_party/mcpmark/tasks/filesystem/standard"
                          / Path(*task.split("__")) / "verify.py")
                env={k:v for k,v in os.environ.items() if k.upper() in {"PATH","SYSTEMROOT","TEMP","TMP","LANG"}}
                env.update(FILESYSTEM_TEST_DIR=str(folder), PYTHONUTF8="1")
                proc=subprocess.run([sys.executable,"-I","-X","utf8",str(native)],env=env,
                                    cwd=folder,capture_output=True,timeout=10)
                if proc.returncode not in {0,1} or proc.stderr:
                    raise RuntimeError(f"Original verifier execution error for {task}")
                original_scores.append(dict(task=task,model=model,state_sha256=sha(dest) if dest.is_file() else None,
                    original_sha256=sha(native),original_passed=(proc.returncode==0),
                    ported_sha256=sha(path),ported_passed=bool(ok)))
            return bool(ok),reason[:220] if reason else ""
        start,reason=score()
        states=[dict(step=0,passed=start,reason=reason)]
        for step,call in enumerate(calls,1):
            tool=call["name"]
            if tool not in {"move_file","write_file","edit_file","create_directory"}:continue
            rawargs=call.get("arguments")
            args=(json.loads(rawargs or "{}") if isinstance(rawargs,str) else rawargs) or {}
            out=outs.get(call["call_id"])
            if out is None:return dict(row,excluded="missing mutation receipt")
            if out.lstrip().lower().startswith(("error","access denied")) or args.get("dryRun"):continue
            target=TARGETS[task]
            if tool=="move_file":
                touched=[relative(args.get(n,"")) for n in ("source","destination")]
                if any(target==p or target.startswith(p+"/") for p in touched):
                    return dict(row,excluded="target affected by move; full fixture required")
                continue
            if relative(args.get("path",""))!=target:continue
            if tool=="write_file" and out.startswith("Successfully wrote"):
                dest.write_bytes(args["content"].encode("utf8"))
            elif tool=="edit_file" and out.startswith("```diff"):
                value=dest.read_bytes().decode("utf8") if dest.is_file() else ""
                # Only exact, unique, non-overlapping substitutions are replayable.
                for edit in args["edits"]:
                    old,new=edit["oldText"],edit["newText"]
                    if not old or value.count(old)!=1:return dict(row,excluded="ambiguous edit text")
                    value=value.replace(old,new,1)
                dest.write_bytes(value.encode("utf8"))
            else:return dict(row,excluded="unsupported mutation receipt on target")
            ok,reason=score()
            states.append(dict(step=step,tool=tool,passed=ok,reason=reason,
                               file_sha256=sha(dest)))
        row.update(states=states,final_passed=states[-1]["passed"],first_write_passed=(
            states[1]["passed"] if len(states)>1 else False))
        row["first_pass"]=next((s["step"] for s in states if s["passed"]),None)
        if row["final_passed"]!=row["published"]: row["excluded"]="published verdict differs"
        return row


if __name__=="__main__":
    collect()
    records=[audit(model,t) for t in TARGETS for model in MODELS]
    usable=[r for r in records if not r.get("excluded")]
    result=dict(planned=len(records),retained=len(usable),published_successes=sum(r["published"] for r in records),
                retained_successes=sum(r["final_passed"] for r in usable),
                first_write_successes=sum(r["first_write_passed"] for r in usable),
                regained=sum(r["first_pass"] is not None and not r["first_write_passed"] for r in usable),
                lost=sum(r["first_pass"] is not None and not r["final_passed"] for r in usable),
                tails=[dict(task=r['task'],model=r['model'],calls=r['total_calls']-r['first_pass'])
                       for r in usable if r["first_pass"] is not None],rows=records)
    (HERE/"round2.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    print(json.dumps({k:v for k,v in result.items() if k!="rows"},indent=2))
