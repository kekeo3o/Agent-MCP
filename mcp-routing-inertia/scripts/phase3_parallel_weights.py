"""Same pinned model bytes, eight global range workers across shards.

Reuses completed official-file ranges. Does not change any model condition.
"""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import time
import urllib.request
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'.cache/phase3/qwen3-8b'
info=json.loads((out/'info.json').read_text(encoding='utf8'));rev=info['sha'];tree=json.loads((out/'tree.json').read_text(encoding='utf8'));block=16*1024*1024
entries=[x for x in tree if x['type']=='file' and (x['path'].endswith(('.safetensors','.json','.txt','.model','.jinja','.md')) or x['path']=='LICENSE')]

def get_part(item):
    x,i=item;name=x['path'];size=x['size'];a=i*block;b=min(size,a+block)-1;folder=out/(name.replace('/','_')+'.ranges');folder.mkdir(exist_ok=True);p=folder/f'{i:05d}'
    if p.exists() and p.stat().st_size==b-a+1:return
    url=f'https://huggingface.co/Qwen/Qwen3-8B/resolve/{rev}/{name}?download=true'
    for attempt in range(5):
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'phase3-public-research','Range':f'bytes={a}-{b}'})
            with urllib.request.urlopen(req,timeout=90) as response:
                if size>block and (response.status!=206 or not response.headers.get('Content-Range','').startswith(f'bytes {a}-')):raise ValueError('Range mismatch')
                data=response.read()
            if len(data)!=b-a+1:raise ValueError('Incomplete range')
            tmp=p.with_suffix('.partial');tmp.write_bytes(data);tmp.replace(p)
            if i%20==0:print(name,i,flush=True)
            return
        except Exception as e:
            with (out/'parallel_errors.jsonl').open('a') as f:f.write(json.dumps(dict(file=name,part=i,attempt=attempt,error=repr(e)))+'\n')
            if attempt==4:raise
            time.sleep(2)

jobs=[]
for x in entries:
    p=out/x['path']
    if not p.exists() or p.stat().st_size!=x['size']:jobs.extend((x,i) for i in range((x['size']+block-1)//block))
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:list(pool.map(get_part,jobs))
manifest=[]
for x in entries:
    p=out/x['path'];size=x['size'];expected=x.get('lfs',{}).get('oid');p.parent.mkdir(exist_ok=True,parents=True)
    if not p.exists():
        tmp=p.with_suffix(p.suffix+'.assembled')
        with tmp.open('wb') as f:
            for i in range((size+block-1)//block):
                with (out/(x['path'].replace('/','_')+'.ranges')/f'{i:05d}').open('rb') as stream:
                    while data:=stream.read(1024*1024):f.write(data)
        tmp.replace(p)
    with p.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    assert p.stat().st_size==size
    if expected and sha!=expected:raise ValueError('Official LFS mismatch')
    manifest.append(dict(repo='Qwen/Qwen3-8B',revision=rev,path=x['path'],bytes=size,sha256=sha,official_lfs_sha256=expected,url=f'https://huggingface.co/Qwen/Qwen3-8B/resolve/{rev}/{x["path"]}'))
    print('Verified',x['path'],flush=True)
(out/'download_manifest.json').write_text(json.dumps(manifest,indent=2))
print('All model files verified',flush=True)
