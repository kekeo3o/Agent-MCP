"""Resumable pinned model download; mirror bytes verified against official source."""
import argparse
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

parser=argparse.ArgumentParser();parser.add_argument('--spec',required=True);args=parser.parse_args()
root=Path.home()/'txk';spec=json.loads(Path(args.spec).read_text());out=Path(spec['destination']).resolve()
assert out.is_relative_to(root);out.mkdir(parents=True,exist_ok=True)
block=8*1024*1024
def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def part(entry,index):
    start=index*block;end=min(start+block,entry['bytes'])-1
    directory=out/'.ranges'/entry['path'];directory.mkdir(parents=True,exist_ok=True)
    path=directory/f'{index:05d}.part'
    if path.exists() and path.stat().st_size==end-start+1:return
    temp=path.with_suffix('.partial');headers=path.with_suffix('.headers')
    command=['curl','-fsSL','--connect-timeout','10','--max-time','90','--retry','3','--retry-delay','1',
             '--max-filesize',str(block),'--range',f'{start}-{end}',entry['url'],'-D',str(headers),'-o',str(temp)]
    result=subprocess.run(command,capture_output=True,text=True)
    ranges=re.findall(r'content-range:\s*bytes\s+(\d+)-(\d+)/(\d+)',headers.read_text(errors='replace').lower()) if headers.exists() else []
    full_small=index==0 and entry['bytes']<=block and not ranges
    assert result.returncode==0 and temp.stat().st_size==end-start+1 and (full_small or tuple(map(int,ranges[-1]))==(start,end,entry['bytes'])), dict(file=entry['path'],part=index,error=result.stderr[-400:])
    temp.replace(path)
jobs=[]
for entry in spec['files']:
    assert re.fullmatch(r'[A-Za-z0-9._-]+',entry['path'])
    if (out/entry['path']).exists():
        assert digest(out/entry['path'])==entry['sha256'];continue
    jobs.extend((entry,index) for index in range((entry['bytes']+block-1)//block)
                if not (out/'.ranges'/entry['path']/f'{index:05d}.part').exists())
errors=[];completed=0
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
    futures=[pool.submit(part,*job) for job in jobs]
    for future in concurrent.futures.as_completed(futures):
        try:future.result();completed+=1
        except Exception as exc:errors.append(repr(exc))
        (out/'transport_progress.json').write_text(json.dumps(dict(completed=completed,total=len(jobs),errors=errors,updated_unix=time.time())))
        if completed%100==0:print('ranges',completed,'/',len(jobs),'errors',len(errors),flush=True)
if errors:raise RuntimeError('Incomplete transport; successful chunks retained; rerun same spec')
manifest=[]
for entry in spec['files']:
    path=out/entry['path']
    if not path.exists():
        temp=path.with_suffix('.assembled')
        with temp.open('wb') as stream:
            for index in range((entry['bytes']+block-1)//block):
                with (out/'.ranges'/entry['path']/f'{index:05d}.part').open('rb') as source:
                    while data:=source.read(1024*1024):stream.write(data)
        assert digest(temp)==entry['sha256'];temp.replace(path)
    assert path.stat().st_size==entry['bytes'] and digest(path)==entry['sha256']
    if entry.get('git_oid'):
        data=path.read_bytes();assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==entry['git_oid']
    manifest.append(dict(repo=spec['repo'],revision=spec['revision'],**entry))
    print('VERIFIED',entry['path'],flush=True)
(out/'download_manifest.json').write_text(json.dumps(manifest,indent=2));print('ALL FILES VERIFIED',flush=True)
