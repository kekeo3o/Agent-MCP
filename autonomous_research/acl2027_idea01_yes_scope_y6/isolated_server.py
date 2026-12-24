"""Join this attempt's job before loading the unchanged Y4 stdio implementation."""
import json
import os
from pathlib import Path
import runpy
import sys
import time

import win32api
import win32job


def attach():
    _, folder, job, kind = sys.argv
    folder = Path(folder)
    gate = folder / "ready"
    # Wait for stdio_client to finish the SDK's own process/job setup first.
    deadline = time.monotonic() + 12
    while not gate.exists():
        if time.monotonic() > deadline:
            raise TimeoutError("Controller missing")
        time.sleep(0.01)
    handle = win32job.OpenJobObject(
        win32job.JOB_OBJECT_ASSIGN_PROCESS | win32job.JOB_OBJECT_QUERY, False, job)
    try:
        process = win32api.GetCurrentProcess()
        win32job.AssignProcessToJobObject(handle, process)
        if not win32job.IsProcessInJob(process, handle):
            raise RuntimeError("Unverified job assignment")
    finally:
        # Only the controller retains the kill-on-close handle.
        handle.Close()
    return folder, kind


def serve(folder, kind):
    fixture = folder / "fixture.json"
    identity = folder / "identity.json"
    module = "autonomous_research.acl2027_idea01_yes_scope_y4."
    if kind == "parcel":
        with identity.open("x", encoding="utf8") as stream:
            json.dump(dict(pid=os.getpid(), initial=json.loads(fixture.read_bytes())["state"]), stream)
        sys.argv = ["server", str(fixture)]
        runpy.run_module(module + "server", run_name="__main__")
    elif kind == "business":
        sys.argv = ["sandbox", str(fixture), str(identity)]
        runpy.run_module(module + "sandbox", run_name="__main__")
    else:
        raise ValueError("Unknown fixture type")


if __name__ == "__main__":
    serve(*attach())
