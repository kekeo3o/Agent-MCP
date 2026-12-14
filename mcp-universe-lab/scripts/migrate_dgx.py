"""Stage one isolated DGX release over pinned SSH. Default mode is fully offline."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tarfile
import tempfile
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
HOST = "192.168.204.54"
PIN = "1MJiUjJrfMA7qUTQM9Qa6cD3RdpJjEAk3RCfM+yf8a8="
ASSETS = {
    "cache/upstream.zip": "dd1f7da1b4b3358346f63aab08f0f72aeb830f60b237919956befea44b363582",
    "cache/mcpmark.zip": "e343272a3b10e5056d8064b4dea6707c02fce5b15088fc41d25f00806536406d",
    "cache/threestudio.zip": "87a664c1eca18b8052081943d70e0547561aff35ef60af18aafb9a39db4e5063",
    "cache/node-linux.tar.xz": "f4cb75bb036f0d0eddf6b79d9596df1aaab9ddccd6a20bf489be5abe9467e84e",
}
FILES = [
    *ASSETS, "configs/filesystem/package.json", "configs/filesystem/package-lock.json",
    "configs/pcl.json", "configs/requirements-dgx-py311.lock", "scripts/private_config.py",
    "scripts/api_probe.py", "scripts/cross_server.py", "scripts/run_benchmark.py",
    "scripts/server_smoke.py", "scripts/verify_source.py", "scripts/setup_dgx.sh",
    ".gitignore",
]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def trusted_host():
    for phase in ("phase3", "phase4"):
        report = ROOT.parent / "mcp-routing-inertia/reports" / phase / "ssh_host_fingerprint.json"
        meta = json.loads(report.read_bytes())
        if (meta["host"], meta["algorithm"], meta["sha256"]) != (HOST, "ssh-ed25519", PIN):
            raise ValueError("Historical SSH pin mismatch")
    for line in (ROOT / "cache/host-scanned").read_text().splitlines():
        fields = line.split()
        if fields[:2] == [HOST, "ssh-ed25519"] and len(fields) == 3:
            fingerprint = base64.b64encode(hashlib.sha256(base64.b64decode(fields[2], validate=True)).digest())
            if fingerprint.decode() == PIN:
                return line + "\n"
    raise ValueError("Scanned ED25519 key does not match the historical pin")


def make_bundle(path):
    with tarfile.open(path, "w") as archive:
        for name in FILES:
            entry = ROOT / name
            if entry.resolve() != entry or not entry.is_file():
                raise ValueError(f"Missing or indirect source: {name}")
            if name in ASSETS and digest(entry) != ASSETS[name]:
                raise ValueError(f"Pinned archive SHA-256 mismatch: {name}")
            if name not in ASSETS and re.search(rb"sk-[A-Za-z0-9_-]{16,}", entry.read_bytes()):
                raise ValueError(f"Credential-like literal in transfer input: {name}")
            archive.add(entry, arcname=name, recursive=False)


def private_payload():
    path = Path.home() / ".config/mcp-universe-pcl/.env"
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        match = re.fullmatch(r"""PCL_API_KEY\s*=\s*["']?(sk-[A-Za-z0-9_-]+)["']?\s*""", line)
        if match:
            return ("PCL_API_KEY=" + match.group(1) + "\n").encode()
    raise ValueError("Local private configuration is missing a PCL key")


# The receiver creates a same-directory private inode and publishes it exclusively.
# Existing credentials must already be owned by the SSH account, mode 0600, and match.
INSTALL_KEY = """
import os, pathlib, stat, sys, tempfile
root = pathlib.Path.home() / 'txk'
assert root.resolve() == root and root.is_dir() and root.stat().st_uid == os.getuid()
private = root / '.config' / 'mcp-universe-pcl'
for directory in (private.parent, private):
    directory.mkdir(mode=0o700, exist_ok=True)
    assert directory.resolve() == directory and directory.is_dir() and directory.stat().st_uid == os.getuid()
assert stat.S_IMODE(private.stat().st_mode) == 0o700, 'Existing private directory requires mode 0700'
target = private / '.env'
value = sys.stdin.buffer.read()
assert value.startswith(b'PCL_API_KEY=') and value.endswith(b'\\n') and len(value.splitlines()) == 1
with tempfile.NamedTemporaryFile(dir=private) as tmp:
    tmp.write(value)
    tmp.flush()
    try:
        os.link(tmp.name, target)
    except FileExistsError:
        pass
    mode = target.lstat()
    assert stat.S_ISREG(mode.st_mode) and stat.S_IMODE(mode.st_mode) == 0o600 and mode.st_uid == os.getuid()
    assert target.read_bytes() == value, 'Existing private credential differs; preserved'
"""


def main():
    opts = argparse.ArgumentParser(description=__doc__)
    opts.add_argument("--apply", action="store_true", help="Connect, create a new release and install")
    opts.add_argument("--identity", type=Path, help="Use this SSH identity for batch authentication")
    opts.add_argument("--interactive-auth", action="store_true", help="Allow OpenSSH to prompt on the local TTY")
    args = opts.parse_args()
    host_line = trusted_host()
    with tempfile.TemporaryDirectory(prefix="mcp-universe-migrate-") as tmp:
        known = Path(tmp) / "known_hosts"
        known.write_text(host_line, encoding="ascii")
        bundle = Path(tmp) / "release.tar"
        make_bundle(bundle)
        print(f"Offline validation passed. Matched SSH pin, 4 archive digests, {len(FILES)} approved files.", flush=True)
        if not args.apply:
            return
        batch = "no" if args.interactive_auth else "yes"
        ssh = ["ssh", "-T", "-F", "none", "-o", f"BatchMode={batch}", "-o", "ConnectTimeout=12",
               "-o", "ForwardAgent=no", "-o", "ClearAllForwardings=yes", "-o", "SendEnv=-*",
               "-o", f'UserKnownHostsFile="{known.as_posix()}"', "-o", "GlobalKnownHostsFile=none",
               "-o", "StrictHostKeyChecking=yes", "-o", "HostKeyAlgorithms=ssh-ed25519",
               "-o", "UpdateHostKeys=no"]
        if args.identity:
            ssh += ["-i", str(args.identity.resolve(strict=True)), "-o", "IdentitiesOnly=yes"]
        ssh.append("pcl@" + HOST)
        release = "release-0df6c427-" + uuid4().hex[:12]
        dest = '"$HOME/txk/projects/MCP-Universe/' + release + '"'
        # Check identity and verify path ownership before creating the fresh release.
        reserve = f"""
from pathlib import Path
import os
os.umask(0o077)
base = Path.home() / 'txk'
assert base.resolve() == base and base.is_dir() and base.stat().st_uid == os.getuid()
for child in (base / 'projects', base / 'projects/MCP-Universe'):
    child.mkdir(mode=0o700, exist_ok=True)
    assert child.resolve() == child and child.is_dir() and child.stat().st_uid == os.getuid()
(child / '{release}').mkdir(mode=0o700)
"""
        subprocess.run(ssh + ["python3 -E -c " + shlex.quote(reserve)], check=True)
        print(f"DGX release: ~/txk/projects/MCP-Universe/{release}", flush=True)
        command = (f"set -eu; umask 077; cd {dest}; cat > release.tar; "
                   f"echo '{digest(bundle)}  release.tar' | sha256sum -c -; tar -xf release.tar")
        with bundle.open("rb") as stream:
            subprocess.run(ssh + [command], stdin=stream, check=True)
        subprocess.run(ssh + ["python3 -E -c " + shlex.quote(INSTALL_KEY)], input=private_payload(), check=True)
        subprocess.run(ssh + [f"cd {dest} && bash scripts/setup_dgx.sh"], check=True)


if __name__ == "__main__":
    main()
