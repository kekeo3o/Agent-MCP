"""Authorized local official-source fallback, same locked Qwen bytes.

Reuse already downloaded HF ranges, then use pinned official Qwen ModelScope
file revisions. Whichever verified route finishes first can be SSH-synchronized.
"""
import concurrent.futures
import hashlib
import importlib.util
import json
from pathlib import Path
import time
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'.cache/phase3/qwen3-8b'
spec=importlib.util.spec_from_file_location('public_range_transport',ROOT/'scripts/phase3_wheel_ranges.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.OUT=OUT
hf=json.loads((OUT/'tree.json').read_text(encoding='utf8'));info=json.loads((OUT/'info.json').read_text(encoding='utf8'));ms={x['Path']:x for x in json.loads((OUT.parent/'modelscope_repo_files.json').read_text(encoding='utf8'))['Data']['Files']};BLOCK=m.BLOCK
entries=[x for x in hf if x['type']=='file' and (x['path'].endswith(('.safetensors','.json','.txt','.model','.jinja','.md')) or x['path']=='LICENSE')]
files=[];jobs=[];pending={};failures={};manifest=[]
def commit(f):
    target=OUT/f['filename'];tmp=target.with_suffix(target.suffix+'.assembled')
    if not target.exists():
        with tmp.open('wb') as dst:
            for i in range((f['bytes']+BLOCK-1)//BLOCK):
                with (m.partdir(f)/f'{i:05d}.part').open('rb') as src:
                    while b:=src.read(1024*1024):dst.write(b)
        if m.digest(tmp)!=f['sha256']:raise ValueError('Official SHA mismatch')
        tmp.replace(target)
    if m.digest(target)!=f['sha256']:raise ValueError('Existing model differs from official SHA')
    x=next(x for x in entries if x['path']==f['filename'])
    if not x.get('lfs'):
        b=target.read_bytes()
        if hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()!=x['oid']:raise ValueError('Official HF blob mismatch')
    manifest.append(dict(repo='Qwen/Qwen3-8B',revision=info['sha'],path=f['filename'],bytes=f['bytes'],sha256=f['sha256'],official_lfs_sha256=x.get('lfs',{}).get('oid'),transport_url=f['url']))
    (OUT/'local_modelscope_ready.json').write_text(json.dumps(manifest,indent=2));print('VERIFIED FILE READY',f['filename'],f['bytes'],flush=True)
for x in entries:
    name=x['path'];entry=ms[name];expected=x.get('lfs',{}).get('oid') or entry['Sha256']
    if entry['Sha256']!=expected:raise ValueError('Different official-source content')
    f=dict(filename=name,bytes=x['size'],sha256=expected,url=f'https://modelscope.cn/models/Qwen/Qwen3-8B/resolve/{entry["Revision"]}/{name}');files.append(f)
    if (OUT/name).exists():commit(f);continue
    old=OUT/(name+'.ranges');folder=m.partdir(f);folder.mkdir(parents=True,exist_ok=True)
    if old.exists():
        for p in old.iterdir():
            if not p.is_file() or not p.name.isdigit():continue
            index=int(p.name);start=index*16*1024*1024
            if p.stat().st_size!=min(16*1024*1024,x['size']-start):continue
            with p.open('rb') as stream:
                for j in range(2):
                    data=stream.read(BLOCK)
                    if not data:break
                    dest=folder/f'{index*2+j:05d}.part'
                    if not dest.exists():dest.write_bytes(data)
    needed=[i for i in range((x['size']+BLOCK-1)//BLOCK) if not (folder/f'{i:05d}.part').exists()];pending[name]=len(needed);failures[name]=[];jobs.extend((f,i) for i in needed)
    if not needed:commit(f)
done=0
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
    futures={pool.submit(m.part,f,i):(f,i) for f,i in jobs}
    for future in concurrent.futures.as_completed(futures):
        f,i=futures[future]
        try:future.result();done+=1
        except Exception as e:failures[f['filename']].append(repr(e))
        pending[f['filename']]-=1
        if pending[f['filename']]==0 and not failures[f['filename']]:commit(f)
        if done%50==0:print('Local official-source ranges',done,'/',len(jobs),flush=True)
        (OUT/'local_range_progress.json').write_text(json.dumps(dict(completed_new_parts=done,total_new_parts=len(jobs),failed=sum(map(len,failures.values())),updated_unix=time.time())))
if any(failures.values()):
    (OUT/'local_modelscope_failures.json').write_text(json.dumps(failures,indent=2));raise RuntimeError('Some public ranges failed; successful ranges preserved')
(OUT/'download_manifest.json').write_text(json.dumps(manifest,indent=2));print('ALL IDENTICAL OFFICIAL MODEL FILES VERIFIED',flush=True)
