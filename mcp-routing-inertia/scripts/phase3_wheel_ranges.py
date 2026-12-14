"""Same pinned official PyPI wheel bytes; bounded parallel 8 MiB ranges."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.request
import zipfile
from packaging.tags import cpython_tags,compatible_tags
from packaging.utils import parse_wheel_filename
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'.cache/phase3/remote_wheels';OUT.mkdir(exist_ok=True);BLOCK=8*1024*1024
versions=[tuple(x.split('==')) for l in (ROOT/'requirements-phase3-remote-lock.txt').read_text().splitlines() if re.match(r'^[A-Za-z0-9_-]+==[^ ;]+$',x:=l.strip())]
platforms=['manylinux_2_35_x86_64','manylinux_2_34_x86_64','manylinux_2_28_x86_64','manylinux_2_17_x86_64','manylinux2014_x86_64','manylinux2010_x86_64','manylinux1_x86_64','linux_x86_64'];tags=list(cpython_tags((3,11),platforms=platforms))+list(compatible_tags((3,11),interpreter='cp311',platforms=platforms));rank={t:i for i,t in enumerate(tags)}
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def meta(item):
    name,version=item;p=OUT/(name+'_'+version+'_pypi.json')
    if not p.exists():
        for attempt in range(5):
            try:
                with urllib.request.urlopen(f'https://pypi.org/pypi/{name}/{version}/json',timeout=30) as f:p.write_bytes(f.read())
                break
            except Exception:
                if attempt==4:raise
                time.sleep(1)
    d=json.loads(p.read_text(encoding='utf8'));choices=[]
    for x in d['urls']:
        if x['filename'].endswith('.whl'):
            candidates=[rank[t] for t in parse_wheel_filename(x['filename'])[3] if t in rank]
            if candidates:choices.append((min(candidates),x))
    if not choices:raise RuntimeError('No compatible wheel '+name)
    f=min(choices,key=lambda x:x[0])[1];return dict(name=name,version=version,filename=f['filename'],url=f['url'],sha256=f['digests']['sha256'],bytes=f['size'])
def partdir(f):return OUT/'.ranges'/f['filename']
def part(f,i):
    a=i*BLOCK;b=min(f['bytes'],a+BLOCK)-1;folder=partdir(f);folder.mkdir(parents=True,exist_ok=True);p=folder/f'{i:05d}.part'
    if p.exists() and p.stat().st_size==b-a+1:return
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(f['url'],headers={'Range':f'bytes={a}-{b}'}),timeout=60) as response:
                if response.status!=206 or not response.headers.get('Content-Range','').startswith(f'bytes {a}-{b}/'):raise ValueError('Exact HTTP range not honored')
                data=response.read(b-a+2)
            if len(data)!=b-a+1:raise ValueError('Wrong range size')
            temp=p.with_suffix('.partial');temp.write_bytes(data);temp.replace(p);return
        except Exception as exc:
            with (OUT/'range_errors.jsonl').open('a') as log:log.write(json.dumps(dict(file=f['filename'],part=i,attempt=attempt,error=repr(exc)))+'\n')
            if attempt==3:raise
            time.sleep(1)
def main():
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:files=list(pool.map(meta,versions))
    jobs=[]
    for f in files:
        target=OUT/f['filename'];old=ROOT/'.cache/phase3/mcp_wheels'/f['filename']
        if not target.exists() and old.exists():target.hardlink_to(old)
        if target.exists():
            if digest(target)!=f['sha256']:raise ValueError('Existing mismatch')
            continue
        prefix=target.with_suffix('.whl.partial')
        if prefix.exists():
            folder=partdir(f);folder.mkdir(parents=True,exist_ok=True)
            with prefix.open('rb') as stream:
                for i in range(prefix.stat().st_size//BLOCK):
                    b=stream.read(BLOCK);q=folder/f'{i:05d}.part'
                    if not q.exists():q.write_bytes(b)
        jobs.extend((f,i) for i in range((f['bytes']+BLOCK-1)//BLOCK) if not (partdir(f)/f'{i:05d}.part').exists())
    errors=[];done=0
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures=[pool.submit(part,f,i) for f,i in jobs]
        for future in concurrent.futures.as_completed(futures):
            try:future.result();done+=1
            except Exception as e:errors.append(repr(e))
            if done%25==0:print('Wheel ranges',done,'/',len(jobs),'failed',len(errors),flush=True)
    if errors:
        (OUT/'failed_ranges.json').write_text(json.dumps(errors,indent=2));raise RuntimeError('Some ranges failed; rerun to resume successful ranges')
    for f in files:
        target=OUT/f['filename']
        if not target.exists():
            tmp=target.with_suffix('.assembled')
            with tmp.open('wb') as dst:
                for i in range((f['bytes']+BLOCK-1)//BLOCK):
                    with (partdir(f)/f'{i:05d}.part').open('rb') as src:
                        while b:=src.read(1024*1024):dst.write(b)
            if digest(tmp)!=f['sha256'] or tmp.stat().st_size!=f['bytes']:raise ValueError('Official PyPI SHA mismatch')
            tmp.replace(target)
        print('Verified',f['name'],f['bytes'],flush=True)
    (OUT/'manifest.json').write_text(json.dumps(files,indent=2));(OUT/'requirements.txt').write_text(''.join(n+'=='+v+'\n' for n,v in versions))
    with zipfile.ZipFile(OUT.parent/'remote_wheels.zip','w',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
        for f in files:z.write(OUT/f['filename'],f['filename'])
        for n in ['manifest.json','requirements.txt']:z.write(OUT/n,n)
    print('ALL WHEELS VERIFIED',len(files),sum(f['bytes'] for f in files),flush=True)
if __name__=='__main__':main()
