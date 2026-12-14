"""Official PyPI Linux wheel bundle for the exact remote dependency lock.

No installation into local research env. Public files only; every completed
wheel SHA is checked against PyPI. Interrupted downloads resume by byte range.
"""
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

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'.cache/phase3/remote_wheels';OUT.mkdir(parents=True,exist_ok=True)
lines=(ROOT/'requirements-phase3-remote-lock.txt').read_text().splitlines();versions=[tuple(x.split('==')) for l in lines if re.match(r'^[A-Za-z0-9_-]+==[^ ;]+$',x:=l.strip())]
platforms=['manylinux_2_35_x86_64','manylinux_2_34_x86_64','manylinux_2_28_x86_64','manylinux_2_17_x86_64','manylinux2014_x86_64','manylinux2010_x86_64','manylinux1_x86_64','linux_x86_64'];tags=list(cpython_tags((3,11),platforms=platforms))+list(compatible_tags((3,11),interpreter='cp311',platforms=platforms));rank={t:i for i,t in enumerate(tags)}
def request(url,headers=None):return urllib.request.urlopen(urllib.request.Request(url,headers=headers or {}),timeout=60)
def one(item):
    name,version=item;meta=OUT/(name+'_'+version+'_pypi.json')
    if not meta.exists():
        for i in range(4):
            try:
                with request(f'https://pypi.org/pypi/{name}/{version}/json') as r:meta.write_bytes(r.read())
                break
            except Exception:
                if i==3:raise
                time.sleep(2)
    data=json.loads(meta.read_text(encoding='utf8'));choices=[]
    for f in data['urls']:
        if f['filename'].endswith('.whl'):
            good=[rank[t] for t in parse_wheel_filename(f['filename'])[3] if t in rank]
            if good:choices.append((min(good),f))
    if not choices:raise RuntimeError('No pinned compatible Linux wheel: '+name)
    f=min(choices,key=lambda x:x[0])[1];target=OUT/f['filename'];expected=f['digests']['sha256'];partial=target.with_suffix('.whl.partial')
    old=ROOT/'.cache/phase3/mcp_wheels'/target.name
    if not target.exists() and old.exists():target.hardlink_to(old)
    if not target.exists():
        for attempt in range(6):
            offset=partial.stat().st_size if partial.exists() else 0
            try:
                with request(f['url'],{'Range':f'bytes={offset}-'} if offset else None) as response:
                    append=offset and response.status==206 and response.headers.get('Content-Range','').startswith(f'bytes {offset}-')
                    with partial.open('ab' if append else 'wb') as dst:
                        while b:=response.read(1024*1024):dst.write(b)
                with partial.open('rb') as src:actual=hashlib.file_digest(src,'sha256').hexdigest()
                if actual!=expected:raise ValueError('Official PyPI SHA mismatch: '+name)
                partial.replace(target);break
            except Exception as exc:
                with (OUT/'errors.jsonl').open('a') as log:log.write(json.dumps(dict(name=name,attempt=attempt,error=repr(exc)))+'\n')
                if attempt==5:raise
                time.sleep(2)
    with target.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest()!=expected:raise ValueError('Existing wheel differs')
    print('Verified wheel',name,version,target.stat().st_size,flush=True)
    return dict(name=name,version=version,filename=target.name,sha256=expected,url=f['url'],bytes=target.stat().st_size)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:manifest=list(pool.map(one,versions))
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2));(OUT/'requirements.txt').write_text(''.join(n+'=='+v+'\n' for n,v in versions))
with zipfile.ZipFile(OUT.parent/'remote_wheels.zip','w',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
    for p in OUT.glob('*.whl'):z.write(p,p.name)
    for n in ['manifest.json','requirements.txt']:z.write(OUT/n,n)
print('ALL LINUX WHEELS VERIFIED',len(manifest),sum(x['bytes'] for x in manifest),flush=True)
