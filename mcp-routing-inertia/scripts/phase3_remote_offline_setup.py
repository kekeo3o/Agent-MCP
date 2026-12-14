"""Verify published wheel hashes, install project-only environment, test CUDA."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import zipfile

root = Path.home()/'txk'
project = root/'projects/mcp-routing-inertia'
phase = project/'phase3'
wheel_dir = root/'cache/remote_wheels'
wheel_dir.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(root/'cache/remote_wheels.zip') as archive:
    for name in archive.namelist():
        assert Path(name).name == name and name not in {'.', '..'}
        target = wheel_dir/name
        with archive.open(name) as source, target.open('wb') as destination:
            while block := source.read(1024*1024):
                destination.write(block)
manifest = json.loads((wheel_dir/'manifest.json').read_text())
for record in manifest:
    path = wheel_dir/record['filename']
    with path.open('rb') as source:
        assert hashlib.file_digest(source, 'sha256').hexdigest() == record['sha256']
    assert path.stat().st_size == record['bytes']
print('All wheel SHA256 verified', len(manifest), flush=True)
env = dict(os.environ, UV_CACHE_DIR=str(root/'cache/uv'), TMPDIR=str(root/'tmp'),
           CUDA_VISIBLE_DEVICES='0', CUDA_CACHE_PATH=str(root/'cache/cuda'),
           HF_HOME=str(root/'cache/huggingface'), XDG_CACHE_HOME=str(root/'cache/xdg'))
uv = str(project/'environments/uv')
python = str(project/'environments/phase3/bin/python')
subprocess.run([uv, 'pip', 'install', '--offline', '--no-deps', '--no-index', '--find-links', str(wheel_dir),
                '--python', python, '-r', str(wheel_dir/'requirements.txt')], env=env, check=True)
subprocess.run([uv, 'pip', 'check', '--python', python], env=env, check=True)
freeze = subprocess.run([uv, 'pip', 'freeze', '--python', python], env=env, capture_output=True, text=True, check=True)
(phase/'reports/remote_installed_freeze.txt').write_text(freeze.stdout)
code = '''import json, torch
assert torch.cuda.is_available()
x=torch.ones((128,128),device='cuda',dtype=torch.float16)
y=x@x
torch.cuda.synchronize()
assert y[0,0].item()==128
print(json.dumps(dict(torch=torch.__version__,cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(0),capability=torch.cuda.get_device_capability(0),fp16_matmul=True)))
'''
smoke = subprocess.run([python, '-c', code], env=env, capture_output=True, text=True, check=True)
(phase/'reports/cuda_smoke.json').write_text(smoke.stdout)
print(smoke.stdout, flush=True)
(phase/'reports/offline_setup_completed.json').write_text(json.dumps(dict(status='completed', verified_wheels=len(manifest))))
