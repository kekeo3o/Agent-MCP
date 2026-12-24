"""Real stdio, simulated service waits. No HTTP clients, no credentials."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import time

MOD = "autonomous_research.acl2027_idea01_yes_scope_y5.test_isolation"
PARCEL = dict(
    state=dict(parcel="parcel-test", code="A1C2"),
    tools=[dict(name="lookup_parcel", description="Look up a parcel.",
                parameters=dict(type="object", properties=dict(parcel=dict(type="string")),
                                required=["parcel"], additionalProperties=False))])


def _noisy_server():
    from .isolated_server import attach, serve
    folder, kind = attach()
    if "Y5_OFFLINE_TEST_CANARY" in os.environ:
        raise RuntimeError("child environment not isolated")
    # Give the test a live PID after overflowing any ordinary pipe buffer.
    # The child deliberately keeps stderr inherited until job termination.
    script = """
import os, sys, time, pathlib
for n in range(64):
    os.write(2, b'drain-only-marker-' * 2048)
pathlib.Path(sys.argv[1]).write_text(str(os.getpid()), encoding='ascii')
while True:
    os.write(2, b'X' * 16384)
    time.sleep(.003)
"""
    subprocess.Popen([sys.executable, "-B", "-X", "utf8", "-c", script, str(folder / "noisy.pid")],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=sys.stderr,
                     creationflags=subprocess.CREATE_NO_WINDOW)
    serve(folder, kind)


if __name__ == "__main__" and len(sys.argv) == 4:
    _noisy_server()
    raise SystemExit(0)


import pytest
import win32api
import win32event
import win32job

from autonomous_research.acl2027_idea01_yes_scope_y5 import isolation as iso


def _business():
    folder = Path(__file__).resolve().parent.parent / "acl2027_idea01_yes_scope_y4"
    with (folder / "cases.jsonl").open("rb") as source:
        return json.loads(next(source))


def test_independent_siblings(tmp_path):
    case = _business()
    async def branch(n):
        ev = {}
        async with iso.sandbox(case, tmp_path / str(n), ev) as invoke:
            assert not iso.already_exited(ev)
            assert ev["initial"] == {"records": []} and ev["tools"] == case["tools"]
            name = case["tools"][0]["name"]
            assert (await invoke(name, {"draft_id": "unknown"}))["state"]["records"] == []
            target = case["state"]["items"][n]["id"]
            tr = await invoke(name, {"draft_id": target})
            assert tr["sequence"] == 1 and tr["state"]["records"][0]["draft_id"] == target
        assert ev["clean"] and iso.already_exited(ev)
        with pytest.raises(RuntimeError):
            await invoke(name, {"draft_id": target})
        return ev

    async def scenario():
        a, b = await asyncio.gather(branch(0), branch(1))
        assert a["job"] != b["job"] and a["pid"] != b["pid"]
        assert a["fixture_sha"] == b["fixture_sha"]
    asyncio.run(scenario())


async def _handshake(folder):
    async with asyncio.timeout(5):
        while not (folder / "noisy.pid").exists():
            await asyncio.sleep(.01)
    return int((folder / "noisy.pid").read_text(encoding="ascii"))


def _observe(ev, pid):
    job = win32job.OpenJobObject(win32job.JOB_OBJECT_QUERY, False, ev["job"])
    try:
        proc = win32api.OpenProcess(iso._QUERY, False, pid)
        assert win32job.IsProcessInJob(proc, job)
        assert not win32job.IsProcessInJob(win32api.GetCurrentProcess(), job)
        return proc
    finally:
        job.Close()


def test_early_cancel_and_caught_read_failure(tmp_path):
    async def scenario():
        early, caught = {}, {}
        with pytest.raises(TimeoutError):
            async with asyncio.timeout(.01):
                async with iso.sandbox(PARCEL, tmp_path / "early", early):
                    await asyncio.sleep(320)
        assert early["forced"] and not early["remaining"] and early["stderr_eof"]
        assert early["clean"] == early["verified"]
        # Network adapters may convert read timeouts to ordinary error records.
        async with iso.sandbox(PARCEL, tmp_path / "caught", caught):
            caught["force_cleanup"] = True
        assert caught["forced"] and caught["clean"] and iso.already_exited(caught)
        assert not iso.already_exited({})

    asyncio.run(scenario())


def test_stderr_timeout_cancel_and_other_session(tmp_path, monkeypatch):
    monkeypatch.setenv("Y5_OFFLINE_TEST_CANARY", "excluded-credential-sentinel")
    monkeypatch.setattr(iso, "_SERVER_MODULE", MOD)
    evs = [{}, {}, {}]
    handles = []
    entered = [asyncio.Event() for _ in evs]

    async def branch(n):
        folder = tmp_path / str(n)
        async with iso.sandbox(PARCEL, folder, evs[n]) as invoke:
            handles.append((n, _observe(evs[n], await _handshake(folder))))
            entered[n].set()
            await asyncio.gather(*(flag.wait() for flag in entered))
            if n == 0:
                async with asyncio.timeout(.08):
                    await asyncio.sleep(320)
            else:
                await asyncio.sleep(320)

    async def scenario():
        folder = tmp_path / "2"
        a, b = (asyncio.create_task(branch(n)) for n in (0, 1))
        async with iso.sandbox(PARCEL, folder, evs[2]) as invoke:
            handles.append((2, _observe(evs[2], await _handshake(folder))))
            entered[2].set()
            async with asyncio.timeout(45):
                await asyncio.gather(*(flag.wait() for flag in entered))
                b.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await b
                with pytest.raises(TimeoutError):
                    await a
            for n, proc in handles:
                expected = win32event.WAIT_TIMEOUT if n == 2 else win32event.WAIT_OBJECT_0
                assert win32event.WaitForSingleObject(proc, 0) == expected
            # An unrelated active session must remain usable.
            result = await invoke("lookup_parcel", {"parcel": "parcel-test"})
            assert result == dict(visible=dict(pickup="A1C2"), snapshot=PARCEL["state"])
        assert evs[0]["forced"] and evs[1]["forced"]
        for ev in evs:
            assert ev["clean"] and ev["stdio_closed"]
            assert ev["stderr_eof"] and ev["stderr_bytes"] >= 2 * 1024 * 1024
            assert ev["remaining"] == 0 and ev["total_processes"] >= 2
            assert iso.already_exited(ev)
        assert len({ev["job"] for ev in evs}) == 3
        for marker in (b"excluded-credential-sentinel", b"drain-only-marker-"):
            assert marker not in json.dumps(evs).encode()
            assert all(marker not in f.read_bytes() for f in tmp_path.rglob("*") if f.is_file())

    with subprocess.Popen([sys.executable, "-B", "-c", "import time; time.sleep(120)"],
                          creationflags=subprocess.CREATE_NO_WINDOW, env={"SYSTEMROOT": os.environ["SYSTEMROOT"]},
                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as spare:
        try:
            asyncio.run(scenario())
            assert spare.poll() is None
        finally:
            for _, proc in handles:
                proc.Close()
            if spare.poll() is None:
                spare.kill()
            spare.wait(timeout=5)


async def _crash_only(folder):
    iso._SERVER_MODULE = MOD
    ev = {}
    async with iso.sandbox(PARCEL, folder, ev):
        pid = await _handshake(folder)
        (folder / "proof.json").write_text(json.dumps([ev, pid]), encoding="utf8")
        while not (folder / "crash").exists():
            await asyncio.sleep(.01)
        os._exit(21)  # exit only this short-lived test controller


def test_controller_loss_kills_only_its_tree(tmp_path):
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TMP", "TEMP", "TMPDIR") if k in os.environ}
    handles = []
    with subprocess.Popen([sys.executable, "-B", "-X", "utf8", "-m", MOD, str(tmp_path)],
                          creationflags=subprocess.CREATE_NO_WINDOW, env=env, cwd=iso.ROOT,
                          stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        try:
            until = time.monotonic() + 40
            proof = tmp_path / "proof.json"
            while not proof.exists():
                assert proc.poll() is None and time.monotonic() < until
                time.sleep(.05)
            ev, child_pid = json.loads(proof.read_bytes())
            for pid in (ev["pid"], child_pid):
                handles.append(_observe(ev, pid))
            (tmp_path / "crash").touch()
            assert proc.wait(timeout=8) == 21
            for handle in handles:
                assert win32event.WaitForSingleObject(handle, 5000) == win32event.WAIT_OBJECT_0
            assert iso.already_exited(ev)
        finally:
            for handle in handles:
                handle.Close()
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=5)


if __name__ == "__main__":
    asyncio.run(_crash_only(Path(sys.argv[1])))
