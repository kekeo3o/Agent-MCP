"""Local paths, immutable records and PCL-only catalog. No credentials on import."""
import json, hashlib, os, sys, time, contextlib, re
from datetime import datetime, timezone
from pathlib import Path
import httpx

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
MOD="autonomous_research.acl2027_idea01_yes_scope_y2_glm"
OLD=HERE.with_name("acl2027_idea01_yes_scope_y2")
MODEL="GLM-5.3"
SEED=20261216
BASE="https://llmapi.pcl.ac.cn/v1"
LIMIT,PRE_LIMIT,MAX_TRAJ,CONCURRENCY,TURNS=230,14,54,2,4
PRIMARY=["DeepSeek-V4-Pro","GLM-5.3","Kimi-K3.1-Pro","Qwen4-35B-A3B"]

def now():
    return datetime.now(timezone.utc).isoformat()
def encode(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False)
def sha(data):
    return hashlib.sha256(data).hexdigest()
def signature(obj):
    return sha(encode(obj).encode())
def read(path):
    return json.loads(path.read_bytes())
def lines(path):
    return [json.loads(x) for x in path.read_bytes().splitlines()] if path.exists() else []
def append(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('ab') as f:
        f.write((encode(obj)+'\n').encode())
        f.flush()
        os.fsync(f.fileno())
def freeze(path,obj):
    data=obj if isinstance(obj,bytes) else (json.dumps(obj,ensure_ascii=False,indent=1,allow_nan=False)+'\n').encode()
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if data!=path.read_bytes():raise ValueError("Immutable output differs: "+path.name)
        return
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_bytes(data)
    tmp.replace(path)
@contextlib.contextmanager
def lock():
    with (HERE/'.run.lock').open('a+b') as f:
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
def key(allow):
    if not allow: raise PermissionError("--allow-real is required")
    sys.path.insert(0,str(ROOT/"mcp-universe-lab/scripts"))
    from private_config import pcl_key
    k=pcl_key()
    if not k:raise PermissionError("PCL credential missing")
    return k

def catalog(allow):
    dest=HERE/'catalog.json'
    if dest.exists():return read(dest)
    k=key(allow)
    record=dict(start=now(),type="catalog",attempted=True)
    try:
        with httpx.Client(trust_env=False,timeout=30,follow_redirects=False) as client:
            r=client.get(BASE.rstrip('/')+'/models',headers={"Authorization":"Bearer "+k})
        record["status"]=r.status_code
        r.raise_for_status()
        candidates=r.json()['data']
        record['ids']=sorted({v['id'] for v in candidates if re.fullmatch(r'[a-zA-Z0-9._/-]{1,100}',v['id']) and k not in v['id']})
    except Exception as e:
        record['error']=type(e).__name__
        record["cached"]="Y2 catalog for compatibility checks only"
        record["ids"]=read(OLD/"catalog.json")["ids"]
    record['end']=now()
    freeze(dest,record)
    return record
if __name__=='__main__':
    with lock():print(catalog('--allow-real' in sys.argv))
