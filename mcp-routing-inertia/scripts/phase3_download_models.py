"""Pinned public model files; resumable parallel ranges, verify official LFS SHA."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import sys
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]; CACHE=ROOT/'.cache/phase3'; CACHE.mkdir(exist_ok=True)

def get(url,path):
    if path.exists(): return json.loads(path.read_text(encoding='utf8'))
    for retry in range(4):
        try:
            with urllib.request.urlopen(url,timeout=30) as r:data=r.read()
            result=json.loads(data);path.write_bytes(data);return result
        except Exception:
            if retry==3:raise
            time.sleep(2)

def download(repo,slug):
    out=CACHE/slug;out.mkdir(exist_ok=True)
    info=get(f'https://huggingface.co/api/models/{repo}',out/'info.json');rev=info['sha']
    tree=get(f'https://huggingface.co/api/models/{repo}/tree/{rev}?recursive=true',out/'tree.json')
    entries=[x for x in tree if x['type']=='file' and (x['path'].endswith(('.safetensors','.json','.txt','.model','.jinja','.md')) or x['path']=='LICENSE')]
    manifest=[]
    for x in entries:
        name=x['path'];target=out/name;target.parent.mkdir(parents=True,exist_ok=True)
        url=f'https://huggingface.co/{repo}/resolve/{rev}/{name}?download=true';size=x['size'];expected=x.get('lfs',{}).get('oid')
        if target.exists() and target.stat().st_size==size:
            with target.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
            if expected and sha!=expected:raise ValueError('Existing file hash mismatch')
        else:
            ranges=out/(name.replace('/','_')+'.ranges');ranges.mkdir(exist_ok=True);block=16*1024*1024
            def part(i):
                a=i*block;b=min(size,a+block)-1;p=ranges/f'{i:05d}'
                if p.exists() and p.stat().st_size==b-a+1:return p
                for attempt in range(5):
                    try:
                        req=urllib.request.Request(url,headers={'User-Agent':'phase3-public-research','Range':f'bytes={a}-{b}'})
                        with urllib.request.urlopen(req,timeout=90) as r:
                            if size>block and (r.status!=206 or not r.headers.get('Content-Range','').startswith(f'bytes {a}-')):raise ValueError('Range mismatch')
                            data=r.read()
                        if len(data)!=b-a+1:raise ValueError('Incomplete range')
                        p.write_bytes(data)
                        if i%20==0: print(slug,name,'range',i,flush=True)
                        return p
                    except Exception as e:
                        with (out/'errors.jsonl').open('a') as f:f.write(json.dumps(dict(file=name,part=i,attempt=attempt,error=repr(e)))+'\n')
                        if attempt==4:raise
                        time.sleep(2)
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:parts=list(pool.map(part,range((size+block-1)//block)))
            h=hashlib.sha256();partial=target.with_suffix(target.suffix+'.assembled')
            with partial.open('wb') as dst:
                for p in parts:
                    with p.open('rb') as f:
                        while data:=f.read(1024*1024):h.update(data);dst.write(data)
            sha=h.hexdigest()
            if expected and sha!=expected:raise ValueError('Official SHA mismatch '+name)
            partial.replace(target)
        manifest.append(dict(repo=repo,revision=rev,path=name,bytes=size,sha256=sha,official_lfs_sha256=expected,url=url))
        (out/'download_manifest.json').write_text(json.dumps(manifest,indent=2));print('Verified',slug,name,size,flush=True)
    return manifest

if __name__=='__main__':
    repo=sys.argv[1] if len(sys.argv)>1 else 'Qwen/Qwen3-8B';slug=sys.argv[2] if len(sys.argv)>2 else 'qwen3-8b';download(repo,slug)
