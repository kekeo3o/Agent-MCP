"""Restore the two isolated audit dependency sets without modifying existing environments."""
import os
from pathlib import Path
import shutil
import subprocess

root=Path(__file__).resolve().parent
project=root.parents[2]
venv_bin=Path("Scripts/python.exe") if os.name=="nt" else Path("bin/python")
base=project/"mcp-universe-lab/.venv"/venv_bin
local=root/".harbor"/venv_bin
uv=shutil.which("uv")
if not uv or not base.is_file():
    raise SystemExit("Requires uv and the deployed MCP-Universe evaluation interpreter")
env=dict(os.environ,UV_PYTHON_INSTALL_DIR=str(root/".python"))


def call(*args):
    subprocess.run([uv,*map(str,args)],env=env,cwd=root,check=True)


call("python","install","3.12.12","--no-bin")
if not local.is_file():
    call("venv","--python","3.12.12",root/".harbor")
call("pip","install","--python",local,"pydantic==2.12.5","pydantic-core==2.41.5","toml==0.10.2",
     "typing-inspection==0.4.5","typing-extensions==4.16.0","annotated-types==0.8.0")
call("pip","install","--python",local,"--no-deps",root/"raw/harbor-0.23.0-py3-none-any.whl")
call("pip","install","--python",base,"--target",root/".score-deps","pandas==2.2.0","numpy==1.26.4",
     "openpyxl==3.1.3","et-xmlfile==2.0.0","python-dateutil==2.9.0.post0","six==1.17.0",
     "tzdata==2025.2","pytz==2025.2")
