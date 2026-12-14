"""Resolve Linux MCP closure from existing pinned parent environment, no upgrade.

Download only public official PyPI wheels and verify published SHA256. This is
an offline-transfer fallback for remote metadata timeouts, not a network proxy.
Run with the parent .venv interpreter to reuse its exact versioned SDK closure.
"""
import concurrent.futures
import hashlib
import importlib.metadata as md
import json
from pathlib import Path
import time
import urllib.request
import zipfile
from packaging.requirements import Requirement
from packaging.markers import default_environment
from packaging.tags import cpython_tags,compatible_tags
from packaging.utils import parse_wheel_filename,canonicalize_name

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'.cache/phase3/mcp_wheels';OUT.mkdir(parents=True,exist_ok=True)
env=default_environment();env.update(sys_platform='linux',platform_system='Linux',os_name='posix',python_version='3.11',python_full_version='3.11.14')
work=[('mcp',())];seen=set();versions={}
while work:
    name,extras=work.pop();name=canonicalize_name(name);key=(name,extras)
    if key in seen:continue
    seen.add(key);d=md.distribution(name);versions[name]=d.version
    for text in d.requires or []:
        r=Requirement(text)
        if not r.marker or any(r.marker.evaluate(dict(env,extra=e)) for e in ('',)+extras):work.append((r.name,tuple(sorted(r.extras))))
platforms=['manylinux_2_35_x86_64','manylinux_2_34_x86_64','manylinux_2_28_x86_64','manylinux_2_17_x86_64','manylinux2014_x86_64','linux_x86_64']
tags=list(cpython_tags((3,11),platforms=platforms))+list(compatible_tags((3,11),interpreter='cp311',platforms=platforms));rank={t:i for i,t in enumerate(tags)}
def get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(url,timeout=30) as f:return f.read()
        except Exception:
            if i==3:raise
            time.sleep(2)
def one(item):
    name,version=item;info=json.loads(get(f'https://pypi.org/pypi/{name}/{version}/json'));choices=[]
    for f in info['urls']:
        if not f['filename'].endswith('.whl'):continue
        ts=parse_wheel_filename(f['filename'])[3];valid=[rank[t] for t in ts if t in rank]
        if valid:choices.append((min(valid),f))
    if not choices:raise RuntimeError('No compatible official Linux wheel '+name)
    f=min(choices,key=lambda x:x[0])[1];p=OUT/f['filename'];expected=f['digests']['sha256']
    if not p.exists():p.write_bytes(get(f['url']))
    with p.open('rb') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==expected
    print('wheel',name,version,p.stat().st_size,flush=True);return dict(name=name,version=version,filename=p.name,url=f['url'],sha256=expected)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:manifest=list(pool.map(one,sorted(versions.items())))
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2));(OUT/'requirements.txt').write_text(''.join(f'{n}=={v}\n' for n,v in sorted(versions.items())))
with zipfile.ZipFile(OUT.parent/'mcp_wheels.zip','w',compression=zipfile.ZIP_STORED) as z:
    for p in OUT.iterdir():z.write(p,p.name)
print('Complete wheels',len(manifest),flush=True)
