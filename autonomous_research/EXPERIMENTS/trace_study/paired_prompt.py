"""One public development task, two fixed prompts, offline rule and optional native Agent pair."""
import argparse
import asyncio
from contextlib import redirect_stdout
from datetime import datetime, timezone
from functools import partial
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch
from zipfile import ZipFile

import httpx

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LAB = ROOT / "mcp-universe-lab"
UP = LAB / "upstream"
TASK = "threestudio/requirements_completion"
NATIVE = UP / "third_party/mcpmark/tasks/filesystem/standard" / TASK
PORT = UP / "mcpuniverse/benchmark/configs/mcpmark/configs/filesystem" / (TASK + ".json")
PORT_VERIFIER = UP / "mcpuniverse/evaluator/mcpmark/filesystem" / TASK / "verify.py"
ARCHIVE = LAB / "cache/threestudio.zip"
MENU = ["list_allowed_directories", "list_directory", "search_files", "read_text_file",
        "read_multiple_files", "edit_file", "write_file"]
CHECK_NAMES = {"einops", "kornia", "taming-transformers-rom1504", "openai-clip"}
ENDPOINT = "https://llmapi.pcl.ac.cn/v1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prompts():
    return {"original": (NATIVE / "description.md").read_text(encoding="utf8"),
            "ported": json.loads(PORT.read_bytes())["question"]}


def append_candidates(question):
    items = []
    token = r"[A-Za-z0-9][A-Za-z0-9._-]*"
    for line in question.splitlines():
        if not line.startswith("- "):
            continue
        body = line[2:].strip()
        match = re.fullmatch(token, body) or re.search(r"\((" + token + r")\)$", body)
        if match:
            items.append(match.group(match.lastindex or 0))
    return items


def decode_source(data):
    return data.decode("utf8").splitlines()


def verdict(folder, starting):
    target = folder / "requirements.txt"
    lines = decode_source(target.read_bytes()) if target.is_file() else []
    pos = iter(lines)
    old_lines = decode_source(starting)
    # Check preservation of every old nonblank line in order, permitting inserted lines.
    preserved = all(any(x == old for x in pos) for old in old_lines if old.strip())
    spec = importlib.util.spec_from_file_location("official_port_verifier", PORT_VERIFIER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with redirect_stdout(io.StringIO()):
        passed, reason = mod.verify(folder)
    env = {k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","PATH","TEMP","TMP"}}
    env.update(FILESYSTEM_TEST_DIR=str(folder), PYTHONUTF8="1")
    check = subprocess.run([sys.executable, "-I", "-X", "utf8", str(NATIVE / "verify.py")],
                           env=env, cwd=folder, capture_output=True, timeout=10)
    if check.returncode not in (0,1) or check.stderr:
        raise RuntimeError("Original verifier errored")
    exact = CHECK_NAMES.intersection(s.strip().lower() for s in lines)
    return {"original_verifier": check.returncode == 0, "ported_verifier": bool(passed),
            "ported_reason": reason, "exact_named_entries": sorted(exact),
            "original_nonblank_lines_preserved": preserved, "original_nonblank_lines": sum(
                bool(s.strip()) for s in old_lines), "state_sha256": digest(target.read_bytes())}


def offline():
    with ZipFile(ARCHIVE) as archive:
        starting = archive.read("threestudio/requirements.txt")
    questions = prompts()
    questions["ported_without_added_sections"] = questions["ported"].split("### Required Dependencies to Restore")[0].strip()
    results = {}
    for name, question in questions.items():
        candidates = append_candidates(question)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            new = starting if not candidates else starting.rstrip() + b"\n" + (
                "\n".join(candidates) + "\n").encode("utf8")
            (folder / "requirements.txt").write_bytes(new)
            results[name] = {"candidates": candidates, "prompt_sha256": digest(question.encode()),
                             **verdict(folder, starting)}
    return {"conditions": results, "fixture_sha256": digest(ARCHIVE.read_bytes()),
            "native_verifier_sha256": digest((NATIVE / "verify.py").read_bytes()),
            "port_verifier_sha256": digest(PORT_VERIFIER.read_bytes())}


def write_json(path, data, key=None):
    s = json.dumps(data, indent=2, ensure_ascii=False, default=str)
    if key and key in s:
        raise RuntimeError("Secret unexpectedly present in experiment data")
    path.write_text(s + "\n", encoding="utf8")


async def run_arm(name, question, folder, out, starting, key, runtime, max_rounds, require_typed):
    import openai
    from mcpuniverse.agent.function_call import FunctionCall
    from mcpuniverse.llm.openai import OpenAIModel
    from mcpuniverse.mcp.manager import MCPManager
    from mcpuniverse.tracer import Tracer

    out.mkdir()
    seen = []
    def request_hook(request):
        if str(request.url) != ENDPOINT + "/chat/completions" or len(seen) >= max_rounds:
            raise RuntimeError("Request budget or endpoint mismatch")
        data = json.loads(request.content)
        if require_typed and any("properties" not in tool["function"]["parameters"] for tool in data["tools"]):
            raise RuntimeError("Unusable wire schema")
        # A neutral absolute root serves only the public fixture. Reject local host identity.
        body = request.content.decode("utf8").lower()
        for private in (str(ROOT), str(Path.home())):
            if private.replace("\\","/").lower() in body.replace("\\","/").replace("//","/"):
                raise RuntimeError("Machine-specific project or home path in request")
        seen.append({"utc": datetime.now(timezone.utc).isoformat(), "request": data})
        write_json(out / "wire.json", seen, key)
    def response_hook(response):
        response.read()
        seen[-1].update(status=response.status_code, response=response.json())
        write_json(out / "wire.json", seen, key)

    node = LAB / "runtime/node" / ("node.exe" if os.name == "nt" else "bin/node")
    index = runtime / "node_modules/@modelcontextprotocol/server-filesystem/dist/index.js"
    manager = MCPManager({"filesystem": {"stdio":{"command":str(node), "args":[str(index), str(folder)]}}})
    # The real credential is retained only by the scoped SDK client, never in spans or children.
    model_config = dict(model_name="GLM-5.3", max_completion_tokens=8192, temperature=1,
                        seed=12345, timeout=115, base_url=ENDPOINT, api_key="runtime-only")
    cfg = dict(name="paired-public-task", max_iterations=max_rounds, summarize_tool_response=False,
               servers=[dict(name="filesystem",tools=MENU)])
    model = OpenAIModel(model_config)
    model.generate_async = partial(model.generate_async, timeout=135, retries=0)
    agent = FunctionCall(manager, model, cfg)
    tracer = Tracer()
    summary = {"arm": name, "question_sha256": digest(question.encode()), "model_config": model_config,
               "agent_config": cfg, "start_utc": datetime.now(timezone.utc).isoformat()}
    start = monotonic()
    with httpx.Client(trust_env=False, follow_redirects=False,
                      event_hooks={"request":[request_hook],"response":[response_hook]}) as http:
        with openai.OpenAI(api_key=key, base_url=ENDPOINT, max_retries=0, http_client=http) as sdk:
            create = sdk.chat.completions.create
            def no_retry(**kwargs):
                try:
                    return create(**kwargs)
                except openai.APIError as e:
                    if seen and "response" not in seen[-1]:
                        seen[-1]["sdk_exception_type"] = type(e).__name__
                        write_json(out / "wire.json",seen,key)
                    raise RuntimeError(f"API transport or status error: {type(e).__name__}") from e
            with patch("mcpuniverse.llm.openai.OpenAI", return_value=sdk), patch.object(
                    sdk.chat.completions, "create", no_retry):
                try:
                    await agent.initialize()
                    tools = agent._convert_mcp_tools_to_function_calls(agent._tools)
                    write_json(out / "menu.json",tools,key)
                    answer = await agent.execute(question, tracer=tracer)
                    summary["agent_answer"] = answer.get_response()
                except Exception as exc:
                    summary["exception"] = type(exc).__name__
                finally:
                    await agent.cleanup()
    spans = [span.to_dict() for span in tracer.get_trace()]
    write_json(out / "spans.json", spans, key)
    summary["seconds"] = round(monotonic() - start, 2)
    events = [r for s in spans for r in s["records"] if r["data"].get("type") == "tool"]
    summary["tools"] = [r["data"]["tool_name"] for r in sorted(events,key=lambda r:r["timestamp"])]
    summary["requests"] = len(seen)
    summary["usage"] = [x.get("response",{}).get("usage") for x in seen]
    summary["returned_models"] = [x.get("response",{}).get("model") for x in seen]
    summary["verdict"] = verdict(folder, starting)
    (out / "final_requirements.txt").write_bytes((folder / "requirements.txt").read_bytes())
    write_json(out / "summary.json", summary, key)
    print(name, summary["requests"], summary["verdict"]["ported_verifier"], flush=True)
    return summary


async def live(fixed_schema):
    sys.path.insert(0,str(LAB / "scripts"))
    from private_config import pcl_key
    key = pcl_key()
    for parent in (UP, LAB, *LAB.parents):
        if (parent / ".env").exists():
            raise RuntimeError("Unexpected automatic dotenv path")
    keep = {"SYSTEMROOT","WINDIR","PATH","PATHEXT","COMSPEC","TEMP","TMP","TMPDIR","HOME",
            "USERPROFILE","LOCALAPPDATA","APPDATA","LANG","LC_ALL","SYSTEMDRIVE"}
    for n in list(os.environ):
        if n.upper() not in keep:
            del os.environ[n]
    os.environ.update(PYTHONUTF8="1",PYTHONIOENCODING="utf-8")
    questions = prompts()
    runtime = HERE/"filesystem-zod3" if fixed_schema else LAB/"runtime/filesystem"
    max_rounds = 8 if fixed_schema else 6
    if fixed_schema:
        control = json.loads((HERE/"stdio_schema_control.json").read_bytes())["pinned"]
        assert control["lock_sha256"] == digest((runtime/"package-lock.json").read_bytes()) and control["correct_final_file"]
        questions = dict(reversed(questions.items()))
    out = HERE / "live" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True)
    protocol = "ROUND5_PROTOCOL.md" if fixed_schema else "ROUND4_PROTOCOL.md"
    shutil.copyfile(Path(__file__),out/"launcher.py")
    write_json(out / "protocol.json",dict(order=list(questions),script_sha256=digest(Path(__file__).read_bytes()),
        protocol_sha256=digest((HERE/protocol).read_bytes()),archive_sha256=digest(ARCHIVE.read_bytes()),
        lock_sha256=digest((runtime/"package-lock.json").read_bytes()),max_rounds=max_rounds,fixed_schema=fixed_schema,
        source_commit="0df6c42717f2a618d34f5b271efd05be462b9e4d", gitlink="a684e7a3069f824bf5230a7cffe0a4de2add7f0d"))
    parent = Path.cwd().anchor if os.name == "nt" else "/tmp"
    with TemporaryDirectory(dir=parent,prefix="mcp-public-") as tmp:
        folder = Path(tmp).resolve() / "workspace"
        with ZipFile(ARCHIVE) as archive:
            starting = archive.read("threestudio/requirements.txt")
            for name, question in questions.items():
                for item in archive.infolist():
                    if not item.filename.startswith("threestudio/") or item.is_dir():
                        continue
                    target = (folder / item.filename.split("/",1)[1]).resolve()
                    if not target.is_relative_to(folder) or target == folder:
                        raise ValueError("Invalid public fixture path")
                    target.parent.mkdir(parents=True,exist_ok=True)
                    target.write_bytes(archive.read(item))
                old = Path.cwd()
                os.chdir(folder)
                try:
                    await run_arm(name,question,folder,out/name,starting,key,runtime,max_rounds,fixed_schema)
                finally:
                    os.chdir(old)
                # Both arms use precisely the same neutral root string with freshly restored bytes.
                if folder.resolve().parent != Path(tmp).resolve() or folder.name != "workspace":
                    raise RuntimeError("Unexpected reset path")
                shutil.rmtree(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-real",action="store_true")
    parser.add_argument("--fixed-schema",action="store_true")
    args = parser.parse_args()
    write_json(HERE / "round4_offline.json", offline())
    if args.allow_real:
        asyncio.run(live(args.fixed_schema))
