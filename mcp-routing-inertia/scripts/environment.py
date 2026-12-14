"""Inventory only; never inspect or dump credential environment variables."""
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
info=dict(python=sys.version,executable=sys.executable,platform=platform.platform(),disk_free_bytes=shutil.disk_usage(root).free)
try:
    import torch
    info.update(torch=torch.__version__,torch_cuda=torch.version.cuda,cuda_available=torch.cuda.is_available())
    if torch.cuda.is_available():
        p=torch.cuda.get_device_properties(0)
        info.update(gpu=p.name,gpu_memory=p.total_memory)
except ImportError: info['torch']='not installed'
info['nvidia_smi']=subprocess.run(['nvidia-smi'],capture_output=True,text=True,encoding='utf-8',errors='replace').stdout
(root/'data/metadata').mkdir(parents=True,exist_ok=True)
(root/'data/metadata/environment.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(info,ensure_ascii=True,indent=2))
