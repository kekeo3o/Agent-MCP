"""Storage and fixture constants. No model credential access."""
import contextlib, os, time, sys, ctypes, csv, io, json, hashlib, shutil
from datetime import datetime, timezone
from pathlib import Path
from autonomous_research.acl2027_idea01_yes_scope_y4.common import (
    append, encode, signature, sha, now, read, freeze, lines, space, resource_ok, csv_data)

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
Y4=HERE.with_name(HERE.name[:-1]+'4')
MODELS=['GLM-5.3','DeepSeek-V4-Pro','Qwen4-35B-A3B','Kimi-K3.1-Pro','DeepSeek-V4.1-Flash-1214','GLM-5.2']
FAMILY=dict(zip(MODELS,['GLM','DeepSeek','Qwen','Kimi','DeepSeek','GLM']))
SEED=20261224
BASE='https://llmapi.pcl.ac.cn/v1'
CLOCK=time.monotonic
RUN='Y5-v1.2'
def config(m):
    assert m in MODELS
    return dict(model=m,temperature=0,max_tokens=16384 if FAMILY[m]=='GLM' else 8192,stream=False)

def request(case,history=None):
    return dict(**config(case['model']),messages=case['messages'] if history is None else history,
                tools=[dict(type='function',function=t) for t in case['tools']],tool_choice='auto')

def available():
    class Mem(ctypes.Structure):
        _fields_=[('length',ctypes.c_uint32),('load',ctypes.c_uint32),('total',ctypes.c_uint64),
                  ('free',ctypes.c_uint64),('other',ctypes.c_uint64*5)]
    x=Mem()
    x.length=ctypes.sizeof(x)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(x)):raise ctypes.WinError()
    return x.free//2**20

def scratch():
    t=ROOT/'.cache'/'y5v12'/str(os.getpid())
    t.mkdir(parents=True,exist_ok=True)
    for k in ('TEMP','TMP','TMPDIR'):os.environ[k]=str(t)
    import tempfile
    tempfile.tempdir=str(t)
    return t

@contextlib.contextmanager
def lock(root=HERE):
    import msvcrt
    with (root/'.run.lock').open('a+b') as h:
        h.seek(0)
        msvcrt.locking(h.fileno(),msvcrt.LK_NBLCK,1)
        yield

def stamp():
    return dict(at=now(),mono=CLOCK())

def digest(path):
    return sha(path.read_bytes())

def export_csv(path,rows,header=()):
    rows=list(rows)
    if not rows and not header:raise ValueError(path.name)
    keys=header or list(dict.fromkeys(k for r in rows for k in r))
    out=io.StringIO(newline='')
    w=csv.DictWriter(out,fieldnames=keys,lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow({k:encode(v) if isinstance(v,(list,dict)) else v for k,v in r.items()})
    freeze(path, out.getvalue().encode('utf-8-sig'))

def table(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def estimate(k):
    b=read(HERE/'baseline.json')
    slots=(840+192)*k+6
    # At most 4 model responses plus 3 failed attempts. Include journals, temporary files and Git.
    worst=slots*(4*b['y4_max']+7*65536+16384)*2
    return dict(k=k,slots_including_pre=slots,estimated_bytes=worst,reference_mean=b['y4_mean'],
                reference_max=b['y4_max'],space=space(),memory_mib=available(),**stamp())

def path_for(c):
    return 'preflight' if c['module']=='pre' else 'y5'+c['module'][0].lower()
