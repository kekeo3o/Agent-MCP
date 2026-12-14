"""Restore the ten Phase 3 easy tasks, with the original DGX byte-level checks."""

import hashlib
import json
import os
import shutil
import subprocess
import zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath

PROJECT = Path(__file__).resolve().parents[1]
REFERENCE = PROJECT / "results/phase3/exp17/qwen8b_native_public10_v3"
MCPMARK = PROJECT / "data/metadata/phase3/external/eval-sys__mcpmark"
EASY = MCPMARK / "tasks/filesystem/easy"
TEMPLATES = PROJECT / ".cache/phase4/filesystem"
CACHE = PROJECT / ".cache/phase3_pcl"
NODE_HOME = CACHE / "node-v22.16.0-win-x64"
INSTALL = CACHE / "filesystem-server"
NPM_PINS = Path(__file__).parent / "phase3_pcl_npm"
REVISION = "cd45b7f57923b9b3985467f5139927575f83141c"
NODE_ARCHIVE_SHA = "21c2d9735c80b8f86dab19305aa6a9f6f59bbc808f68de3eef09d5832e3bfbbd"
ARCHIVE_SHA = {
    "file_context": "d133c03da0ea824a41dbae4ae9af38cf3c4086a0145174aad0ea5666249bbcd8",
    "file_property": "99d5449cef45bfcda6e5260f6ef4cd356bdbae59818d37ffa840054cdee19ec4",
    "folder_structure": "231f9d42040216bb64d4148154b89040f00ac830271dc8f338ac2df719424137",
    "legal_document": "225e469124d2159a2ba5b77b2d39805ac2cce8099870a7482fb37a630dd74c09",
    "papers": "927da33d642186fbf23eb551bb52171cc0b8902813c238de1a41fb258e7bf28d",
    "student_database": "b070246c99332f817a65fd4ad50b6a60db3ad635718915afae7a12d463358633",
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def reference_rows():
    return {r["task_id"]: r for r in read_json(REFERENCE / "per_sample_results.json")
            if r["condition"] == "all_tools"}


def task_paths():
    paths = [EASY / task_id for task_id in sorted(reference_rows())]
    if len(paths) != 10 or read_json(MCPMARK / "commit.json")["sha"] != REVISION:
        raise ValueError("Phase 3 task set or MCPMark revision changed")
    blobs = {obj["path"]: obj["sha"] for obj in read_json(MCPMARK / "tree.json")["tree"]}
    for task in paths:
        for file in (task / "description.md", task / "verify.py"):
            data = file.read_bytes()
            blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
            if blob != blobs[file.relative_to(MCPMARK).as_posix()]:
                raise ValueError(f"Upstream blob mismatch for {file}")
    return paths


def prepare(task, sandbox):
    """Unpack a fresh isolated directory; verify every model-accessible initial file."""
    task = Path(task).resolve()
    task_id = task.relative_to(EASY).as_posix()
    row = reference_rows()[task_id]
    category = task.parent.name
    archive = TEMPLATES / f"{category}.zip"
    if digest(archive) != ARCHIVE_SHA[category]:
        raise ValueError(f"Changed public fixture: {archive}")
    sandbox = Path(sandbox).resolve()
    sandbox.mkdir(parents=True, exist_ok=True)
    if any(sandbox.iterdir()):
        raise FileExistsError(f"Expected empty trial sandbox: {sandbox}")
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            member = PurePosixPath(entry.filename)
            if member.parts[0] != category:
                continue  # Ignore the sibling macOS archive metadata.
            if (".." in member.parts or (entry.external_attr >> 16) & 0o170000 == 0o120000
                    or not (sandbox / member).resolve().is_relative_to(sandbox)):
                raise ValueError("Unexpected path in pinned fixture")
            z.extract(entry, sandbox)
    allowed = sandbox / category
    initial = {p.relative_to(allowed).as_posix(): digest(p)
               for p in allowed.rglob("*") if p.is_file()}
    old = read_json(REFERENCE / "trials" / row["trial_id"] / "initial_file_hashes.json")
    if initial != old:
        raise ValueError(f"Initial fixture differs from DGX trial {row['trial_id']}")
    return allowed, initial


def paths_allowed(args, allowed):
    """Apply the DGX absolute-root rule before dispatch; guard Windows special paths."""
    values = [args[k] for k in ("path", "source", "destination") if k in args]
    if "paths" in args:
        if not isinstance(args["paths"], list):
            return False
        values.extend(args["paths"])
    root = Path(allowed).resolve()
    for value in values:
        if not isinstance(value, str) or not value or "\0" in value:
            return False
        if os.name == "nt":
            win = PureWindowsPath(value)
            if (not win.is_absolute() or win.drive.casefold() != root.drive.casefold()
                    or any(":" in part or PureWindowsPath(part).is_reserved()
                           for part in win.parts[1:])):
                return False
        try:
            if not Path(value).resolve().is_relative_to(root):
                return False
        except (OSError, ValueError, RuntimeError):
            return False
    return True


def runtime():
    node = NODE_HOME / "node.exe"
    server = INSTALL / "node_modules/@modelcontextprotocol/server-filesystem/dist/index.js"
    for f, expected in (
        (node, "c5ff4c736112dd483c750fd4149d30c8a116db1a49b8b3ec88be4b65e6c86c19"),
        (server, "ce7bdceccfac6d848687bc7067167c72269bc3dbb6312261f5e9b9f481286ec7"),
        (INSTALL / "package-lock.json", digest(NPM_PINS / "package-lock.json")),
    ):
        if digest(f) != expected:
            raise ValueError(f"Changed pinned runtime: {f}")
    return node, server


def assets_manifest():
    paths = task_paths()
    node, server = runtime()
    return {
        "mcpmark_revision": REVISION, "node_version": "22.16.0", "node_target": "win-x64",
        "server_filesystem_version": "2025.8.21", "archives_sha256": ARCHIVE_SHA,
        "node_sha256": digest(node), "server_entrypoint_sha256": digest(server),
        "npm_lock_sha256": digest(NPM_PINS / "package-lock.json"),
        "tasks": {p.relative_to(EASY).as_posix(): {
            f: digest(p / f) for f in ("description.md", "verify.py")
        } for p in paths},
    }


def install_runtime():
    """Recreate the Windows cache from the official Node ZIP and locked npm graph."""
    CACHE.mkdir(parents=True, exist_ok=True)
    archive = CACHE / "node-win.zip"
    if not archive.exists():
        subprocess.run(["curl.exe", "-fL", "--retry", "2", "--max-time", "180", "-o",
                        str(archive), "https://nodejs.org/dist/v22.16.0/node-v22.16.0-win-x64.zip"],
                       check=True)
    if digest(archive) != NODE_ARCHIVE_SHA:
        raise ValueError("Node ZIP checksum mismatch")
    if not NODE_HOME.exists():
        with zipfile.ZipFile(archive) as z:
            z.extractall(CACHE)
    INSTALL.mkdir(exist_ok=True)
    for name in ("package.json", "package-lock.json"):
        shutil.copyfile(NPM_PINS / name, INSTALL / name)
    subprocess.run([str(NODE_HOME / "node.exe"), str(NODE_HOME / "node_modules/npm/bin/npm-cli.js"),
                    "ci", "--ignore-scripts", "--no-audit", "--no-fund",
                    "--cache", str(CACHE / "npm")], cwd=INSTALL, check=True)
    runtime()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--install-runtime", action="store_true")
    if parser.parse_args().install_runtime:
        install_runtime()
    print(json.dumps(assets_manifest(), indent=2))
