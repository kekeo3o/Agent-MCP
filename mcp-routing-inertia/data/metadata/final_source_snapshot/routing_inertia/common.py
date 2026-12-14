import hashlib
import json
import logging
import os
import pathlib
import platform
import sys
from datetime import datetime, timezone
import importlib.metadata
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
for variable,relative in [('MPLCONFIGDIR','.cache/matplotlib'),('HF_HOME','.cache/huggingface'),('TORCH_HOME','.cache/torch'),('XDG_CACHE_HOME','.cache')]:
    os.environ[variable]=str(ROOT/relative)
os.environ['HF_HUB_DISABLE_TELEMETRY']='1'
os.environ['TOKENIZERS_PARALLELISM']='false'
RAW = ROOT/'data/raw'
PROCESSED = ROOT/'data/processed'

def dump(path, obj):
    path=pathlib.Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,default=lambda x:x.item() if isinstance(x,np.generic) else str(x)),encoding='utf-8')

def load(path): return json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
def sha(path): return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def split(task_id): return 'dev' if int(hashlib.sha256(task_id.encode()).hexdigest()[:8],16)%5==0 else 'test'

def setup_run(name,config):
    out=ROOT/'results'/name
    if (out/'run_config.json').exists(): raise FileExistsError(f'Run already exists: {out}; choose a new --run-name (partial runs preserved)')
    out.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s',handlers=[logging.FileHandler(out/'execution.log',encoding='utf-8'),logging.StreamHandler(sys.stdout)],force=True)
    sources={str(p.relative_to(ROOT)):sha(p) for p in ROOT.rglob('*.py') if '.venv' not in p.parts and '.cache' not in p.parts}
    metadata={str(p.relative_to(ROOT)):sha(p) for p in RAW.glob('*') if p.is_file()}
    dump(out/'run_config.json',dict(config=config,created_at=datetime.now(timezone.utc).isoformat(),python=sys.version,platform=platform.platform(),project_git_commit=None,project_git_note='workspace has no .git; source SHA256 recorded',sources=sources,dependency_lock_sha256={p.name:sha(p) for p in ROOT.glob('requirements*') if p.is_file()},raw_sha256=metadata,dependencies={d.metadata['Name']:d.version for d in importlib.metadata.distributions()}))
    return out

def distribution(values):
    a=np.asarray(values,dtype=float)
    return {k:float(v) for k,v in zip(['min','p25','median','p75','p95','max'],np.quantile(a,[0,.25,.5,.75,.95,1]))} if len(a) else {}
