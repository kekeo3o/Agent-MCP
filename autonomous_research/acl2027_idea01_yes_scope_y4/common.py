"""Local paths, immutable records and PCL-only catalog. No credentials on import."""
import json, hashlib, os, sys, time, contextlib, re
from datetime import datetime, timezone
from pathlib import Path
import httpx

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
MOD="autonomous_research.acl2027_idea01_yes_scope_y4"
SEED=20261218
BASE="https://llmapi.pcl.ac.cn/v1"
CONCURRENCY,TURNS=4,4
MODELS=["GLM-5.3","DeepSeek-V4-Pro","Qwen4-35B-A3B","Kimi-K3.1-Pro"]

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
        record['ids']=[]
    record['end']=now()
    if record.get('error'):
        append(HERE/'catalog_errors.jsonl',record)
        raise RuntimeError('PCL catalog unavailable')
    freeze(dest,record)
    return record
if __name__=='__main__':
    with lock():print([m for m in MODELS if m in catalog('--allow-real' in sys.argv)['ids']])

def space():
    from shutil import disk_usage
    return dict(project=disk_usage(ROOT).free,system=disk_usage('C:/').free if os.name=='nt' else None)

def resource_ok():
    s=space()
    return s["project"]>1_073_741_824 and (s["system"] is None or s["system"]>536_870_912)

def csv_data(rows):
    import csv,io
    stream=io.StringIO(newline='')
    w=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return stream.getvalue().encode('utf-8-sig')
