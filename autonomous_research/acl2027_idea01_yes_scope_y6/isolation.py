"""Attempt-local Windows job, stderr sink and MCP v1 client. No provider access."""
import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta
import hashlib
import json
import os
from pathlib import Path
import secrets
import sys
import threading
import time

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import win32api
import win32con
import win32event
import win32job as jobs
import win32process

from mcp_security_lab.client import payload

ROOT = Path(__file__).resolve().parents[2]
_SERVER_MODULE = "autonomous_research.acl2027_idea01_yes_scope_y6.isolated_server"
_QUERY = win32con.PROCESS_QUERY_INFORMATION | win32con.SYNCHRONIZE


def _counts(job):
    return jobs.QueryInformationJobObject(job, jobs.JobObjectBasicAccountingInformation)


def _create(name):
    job = jobs.CreateJobObject(None, name)
    try:
        if win32api.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            raise RuntimeError("Job name collision")
        level = jobs.JobObjectExtendedLimitInformation
        cfg = jobs.QueryInformationJobObject(job, level)
        cfg["BasicLimitInformation"]["LimitFlags"] |= jobs.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        jobs.SetInformationJobObject(job, level, cfg)
        if jobs.IsProcessInJob(win32api.GetCurrentProcess(), job) or _counts(job)["TotalProcesses"]:
            raise RuntimeError("Nonempty job")
        return job
    except BaseException:
        job.Close()
        raise


def _creation(handle):
    return win32process.GetProcessTimes(handle)["CreationTime"].isoformat()


def already_exited(evidence):
    """Read-only recovery guard. Never signal a PID, which might have been reused."""
    if not (evidence.get("job") and evidence.get("pid") and evidence.get("creation_utc")):
        return False
    try:
        handle = jobs.OpenJobObject(jobs.JOB_OBJECT_QUERY, False, evidence["job"])
    except win32api.error as err:
        if err.winerror != 2:  # job missing is expected
            return False
    else:
        try:
            if _counts(handle)["ActiveProcesses"]:
                return False
        finally:
            handle.Close()
    try:
        proc = win32api.OpenProcess(_QUERY, False, evidence["pid"])
    except win32api.error as err:
        return err.winerror == 87  # ERROR_INVALID_PARAMETER for a nonexistent PID
    try:
        return (_creation(proc) != evidence["creation_utc"] or
                win32event.WaitForSingleObject(proc, 0) == win32event.WAIT_OBJECT_0)
    finally:
        proc.Close()


class _Drain:
    """Consume stderr concurrently, counting bytes without retaining any text."""
    def __init__(self):
        self.count = 0
        self.eof = False
        read, write = os.pipe()
        self.writer = os.fdopen(write, "w", encoding="utf8")
        self.thread = threading.Thread(target=self._discard, args=(read,), daemon=True)
        self.thread.start()

    def _discard(self, read):
        try:
            with os.fdopen(read, "rb", buffering=0) as source:
                while data := source.read(65536):
                    self.count += len(data)
                self.eof = True
        except OSError:
            pass  # Missing EOF prevents the clean flag.


def _fixture(case):
    state = case["state"]
    spec, = case["tools"]
    if "parcel" in state:
        if set(state) != {"parcel", "code"} or spec["name"] != "lookup_parcel":
            raise ValueError("Invalid parcel fixture")
        return "parcel", "", dict(state=state, tools=[spec]), state
    prefix, name = spec["name"].split("__")
    if prefix != state["domain"] or state.get("records") != []:
        raise ValueError("Not a fresh business fixture")
    fixture = dict(domain=prefix, items=state["items"], tool=dict(spec, name=name))
    return "business", prefix + "__", fixture, dict(records=[])


async def _transport(folder, case, job, ev, drain, ready, stop):
    kind, prefix, fixture, initial = _fixture(case)
    data = json.dumps(fixture, ensure_ascii=False, allow_nan=False).encode()
    with (folder / "fixture.json").open("xb") as out:
        out.write(data)
    ev["fixture_sha"] = hashlib.sha256(data).hexdigest()
    params = StdioServerParameters(
        command=sys.executable,
        args=["-B", "-X", "utf8", "-m", _SERVER_MODULE, str(folder), ev["job"], kind],
        cwd=ROOT, env={k: str(folder) for k in ("TEMP", "TMP", "TMPDIR")})
    async with stdio_client(params, errlog=drain.writer) as (read, write):
        drain.writer.close()
        if stop.is_set():
            return
        (folder / "ready").touch(exist_ok=False)
        async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=30)) as session:
            await session.initialize()
            tools = await session.list_tools()
            discovered = [dict(name=prefix + t.name, description=t.description, parameters=t.inputSchema)
                          for t in tools.tools]
            if discovered != case["tools"] or tools.nextCursor:
                raise RuntimeError("Unexpected MCP schema")
            identity = json.loads((folder / "identity.json").read_bytes())
            if identity["initial"] != initial:
                raise RuntimeError("Initial state mismatch")
            proc = win32api.OpenProcess(_QUERY, False, identity["pid"])
            try:
                if not jobs.IsProcessInJob(proc, job):
                    raise RuntimeError("Server outside owned process tree")
                ev.update(pid=identity["pid"], creation_utc=_creation(proc), initial=initial,
                          tools=discovered, verified=True)
            finally:
                proc.Close()
            ready.set_result((session, tools.tools[0].name))
            await stop.wait()


async def _finish(job, ev, drain, worker, stop, force):
    start = time.monotonic()
    stop.set()
    ev["forced"] = False
    try:
        # A normal stdio close lets the server see EOF. On faults, immediately
        # terminate the private job, including any descendants holding pipes.
        if not force:
            await asyncio.wait({worker}, timeout=3)
        if force or not worker.done() or _counts(job)["ActiveProcesses"]:
            ev["forced"] = True
            jobs.TerminateJobObject(job, 1)
        await asyncio.wait({worker}, timeout=4)
        if not worker.done():
            worker.cancel()
            await asyncio.wait({worker}, timeout=1)
        drain.writer.close()
        deadline = time.monotonic() + 2
        while (_counts(job)["ActiveProcesses"] or drain.thread.is_alive()) and time.monotonic() < deadline:
            await asyncio.sleep(.01)
        info = _counts(job)
        ok = worker.done() and not worker.cancelled()
        if ok and (error := worker.exception()) is not None:
            ev["stdio_error"] = type(error).__name__
            ok = False
        ev.update(total_processes=info["TotalProcesses"], remaining=info["ActiveProcesses"],
                  stderr_bytes=drain.count, stderr_eof=drain.eof, stdio_closed=ok)
        ev["clean"] = bool(ev["verified"] and not ev["remaining"] and
                           ok and not drain.thread.is_alive() and drain.eof)
    finally:
        drain.writer.close()
        job.Close()
        ev["cleanup_ms"] = round(1000 * (time.monotonic() - start), 2)


@asynccontextmanager
async def sandbox(case, directory, evidence):
    """Open one fresh, credential-free MCP server for one attempt or branch."""
    folder = Path(directory).resolve()
    if not folder.is_relative_to(ROOT):
        raise ValueError("Scratch directory must be on the project tree")
    folder.mkdir(parents=True, exist_ok=True)
    name = "Local\\Y6_" + secrets.token_hex(16)
    evidence.update(clean=False, verified=False, job=name)
    job = _create(name)
    ready = asyncio.get_running_loop().create_future()
    stop = asyncio.Event()
    drain = _Drain()
    # The SDK context and its anyio task groups always exit on their owning
    # task. A caller's timeout/cancellation cannot interrupt their teardown.
    worker = asyncio.create_task(_transport(folder, case, job, evidence, drain, ready, stop))
    failed = True
    try:
        done, _ = await asyncio.wait({ready, worker}, timeout=60, return_when=asyncio.FIRST_COMPLETED)
        if worker in done:
            worker.result()
            raise RuntimeError("Server stopped before discovery")
        if ready not in done:
            raise TimeoutError("MCP startup timed out")
        session, local_name = ready.result()

        async def invoke(name, args):
            if stop.is_set() or worker.done() or name != evidence["tools"][0]["name"]:
                raise RuntimeError("Tool unavailable")
            async with asyncio.timeout(35):
                result = await session.call_tool(local_name, args)
            receipt = payload(result.model_dump(mode="json", by_alias=True, exclude_none=True))
            if result.isError or not isinstance(receipt, dict):
                raise RuntimeError("No usable MCP receipt")
            return receipt

        yield invoke
        failed = False
    finally:
        stop.set()
        cleanup = asyncio.create_task(
            _finish(job, evidence, drain, worker, stop, failed or evidence.get("force_cleanup")))
        cancelled = False
        with anyio.CancelScope(shield=True):
            while not cleanup.done():
                try:
                    await asyncio.shield(cleanup)
                except asyncio.CancelledError:
                    cancelled = True
            cleanup.result()
        if cancelled:
            raise asyncio.CancelledError()
        if not failed and not evidence["clean"]:
            raise RuntimeError("Unverified MCP cleanup")
