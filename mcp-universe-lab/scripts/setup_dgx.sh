#!/usr/bin/env bash
# Linux API-only release created by migrate_dgx.py.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
lab=$(pwd -P)
[[ "$lab" == "$HOME/txk/projects/MCP-Universe/release-"* && -f release.tar ]]
[[ "$(uname -sm)" == "Linux x86_64" ]]
mkdir -p logs cache/fixtures runtime/filesystem evidence
export TMPDIR="$lab/cache/tmp" PIP_CACHE_DIR="$lab/cache/pip" XDG_CACHE_HOME="$lab/cache/xdg"
export PIP_NO_INPUT=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONNOUSERSITE=1 CUDA_VISIBLE_DEVICES=""
export PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 MCP_UNIVERSE_PCL_ENV="$HOME/txk/.config/mcp-universe-pcl/.env"
mkdir -p "$TMPDIR"
python_bin=${DGX_PYTHON:-}
if [[ -z "$python_bin" ]]; then
    for candidate in python3.11 "$HOME/txk/projects/mcp-routing-inertia/environments/mcp-smoke/bin/python"; do
        if "$candidate" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 11))' 2>/dev/null; then
            python_bin=$candidate
            break
        fi
    done
fi
if [[ -z "$python_bin" ]]; then
    echo "Set DGX_PYTHON to an available Python 3.11 interpreter and rerun." >&2
    exit 1
fi
"$python_bin" -c 'import sys; assert sys.version_info[:2] == (3, 11); print(sys.version)'
sha256sum -c <<'SUMS'
dd1f7da1b4b3358346f63aab08f0f72aeb830f60b237919956befea44b363582  cache/upstream.zip
e343272a3b10e5056d8064b4dea6707c02fce5b15088fc41d25f00806536406d  cache/mcpmark.zip
87a664c1eca18b8052081943d70e0547561aff35ef60af18aafb9a39db4e5063  cache/threestudio.zip
f4cb75bb036f0d0eddf6b79d9596df1aaab9ddccd6a20bf489be5abe9467e84e  cache/node-linux.tar.xz
SUMS
"$python_bin" - <<'PY'
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import os, shutil, stat
for filename, prefix, destination in [
    ("upstream.zip", "MCP-Universe-0df6c42717f2a618d34f5b271efd05be462b9e4d", "upstream"),
    ("mcpmark.zip", "mcpmark-a684e7a3069f824bf5230a7cffe0a4de2add7f0d", "upstream/third_party/mcpmark"),
    ("threestudio.zip", "threestudio", "cache/fixtures/threestudio"),
]:
    with ZipFile(Path("cache") / filename) as archive:
        for item in archive.infolist():
            parts = PurePosixPath(item.filename).parts
            if parts[0] != prefix or len(parts) < 2 or item.is_dir():
                continue
            assert ".." not in parts
            target = Path(destination).joinpath(*parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            if stat.S_ISLNK(item.external_attr >> 16):
                link = archive.read(item).decode()
                assert link == "postgres" and target.parent.name == "tasks"
                if not target.is_symlink():
                    target.symlink_to(link)
                assert os.readlink(target) == link
            elif target.exists():
                assert not target.is_symlink() and target.read_bytes() == archive.read(item), f"Changed file: {target}"
            else:
                with archive.open(item) as source, target.open("xb") as out:
                    shutil.copyfileobj(source, out)
PY
"$python_bin" scripts/verify_source.py cache/upstream.zip upstream
if [[ ! -e runtime/node ]]; then
    staging=$(mktemp -d "$lab/cache/node-stage.XXXXXX")
    tar -xJf cache/node-linux.tar.xz -C "$staging"
    mv -T "$staging/node-v22.16.0-linux-x64" runtime/node
fi
export PATH="$lab/runtime/node/bin:$PATH"
[[ "$(node --version)" == "v22.16.0" ]]
for asset in package.json package-lock.json; do
    if [[ -e runtime/filesystem/$asset ]]; then
        cmp "configs/filesystem/$asset" "runtime/filesystem/$asset"
    else
        cp "configs/filesystem/$asset" "runtime/filesystem/$asset"
    fi
done
npm ci --prefix runtime/filesystem --cache "$lab/cache/npm" --ignore-scripts --no-audit --no-fund
if [[ ! -x .venv/bin/python ]]; then "$python_bin" -m venv .venv; fi
py="$lab/.venv/bin/python"
"$py" -c 'import sys; from pathlib import Path; assert Path(sys.prefix).resolve() == Path(".venv").resolve() and sys.prefix != sys.base_prefix'
"$py" -m pip install -r configs/requirements-dgx-py311.lock
"$py" -m pip install --no-deps -e upstream
"$py" -m pip check
"$py" -m pip freeze --all > "logs/linux-freeze-$(date -u +%Y%m%dT%H%M%S%NZ).txt"
"$py" scripts/server_smoke.py
"$py" -m pytest -q upstream/tests/mcp/test_server_config.py upstream/tests/tracer/test_tracer_types.py
echo "DGX stdio and offline tests completed."
