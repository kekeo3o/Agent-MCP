"""Same official Qwen bytes, bounded resumable 8 MiB HTTP ranges, 8 workers."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

ROOT=Path.home()/'txk';P=ROOT/'projects/mcp-routing-inertia/phase3';OUT=ROOT/'models/qwen/qwen3-8b';BLOCK=8*1024*1024
hf=json.loads((P/'configs/qwen8b_hf_tree.json').read_text());info=json.loads((P/'configs/qwen8b_hf_info.json').read_text());ms={x['Path']:x for x in json.loads((P/'configs/qwen8b_modelscope_files.json').read_text())['Data']['Files']}
entries=[x for x in hf if x['type']=='file' and (x['path'].endswith(('.safetensors','.json','.txt','.model','.jinja','.md')) or x['path']=='LICENSE')]
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def url(x):return f'https://modelscope.cn/models/Qwen/Qwen3-8B/resolve/{ms[x["path"]]["Revision"]}/{x["path"]}'
def part_dir(x):return OUT/'.ranges'/x['path']
def transfer(x,i):
    start=i*BLOCK;end=min(x['size'],start+BLOCK)-1;folder=part_dir(x);folder.mkdir(parents=True,exist_ok=True);target=folder/f'{i:05d}.part'
    if target.exists() and target.stat().st_size==end-start+1:return
    tmp=target.with_suffix('.partial');headers=target.with_suffix('.headers')
    result=subprocess.run(['curl','-fsSL','--connect-timeout','10','--max-time','90','--retry','3','--retry-delay','1','--max-filesize',str(BLOCK),'--range',f'{start}-{end}',url(x),'-D',str(headers),'-o',str(tmp)],capture_output=True,text=True)
    ranges=re.findall(r'content-range:\s*bytes\s+(\d+)-(\d+)/(\d+)',headers.read_text(errors='replace').lower()) if headers.exists() else []
    if result.returncode or not ranges or tuple(map(int,ranges[-1]))!=(start,end,x['size']) or tmp.stat().st_size!=end-start+1:raise RuntimeError(json.dumps(dict(file=x['path'],part=i,returncode=result.returncode,error=result.stderr[-300:])))
    tmp.replace(target)
def main():
    OUT.mkdir(parents=True,exist_ok=True);jobs=[]
    for x in entries:
        if not re.fullmatch(r'[A-Za-z0-9._-]+',x['path']):raise ValueError('Untrusted path')
        if (OUT/x['path']).exists():continue
        partial=OUT/(x['path']+'.partial')
        if partial.exists():
            folder=part_dir(x);folder.mkdir(exist_ok=True,parents=True)
            with partial.open('rb') as f:
                for i in range(partial.stat().st_size//BLOCK):
                    b=f.read(BLOCK);q=folder/f'{i:05d}.part'
                    if not q.exists():q.write_bytes(b)
        jobs.extend((x,i) for i in range((x['size']+BLOCK-1)//BLOCK) if not (part_dir(x)/f'{i:05d}.part').exists())
    # Settle all requests even if one fails; no cancellation of unrelated parts.
    errors=[];complete=0
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures={pool.submit(transfer,x,i):(x,i) for x,i in jobs}
        for f in concurrent.futures.as_completed(futures):
            x,i=futures[f]
            try:f.result();complete+=1
            except Exception as e:errors.append(str(e))
            (P/'reports/model_range_progress.json').write_text(json.dumps(dict(completed_new_parts=complete,planned_new_parts=len(jobs),failed=len(errors),updated_unix=time.time())))
            if complete%50==0:print('new ranges',complete,'/',len(jobs),'failures',len(errors),flush=True)
    if errors:
        (P/'reports/model_range_errors.json').write_text(json.dumps(errors,indent=2));raise RuntimeError('Some parts failed; resume completed ranges with same script')
    manifest=[]
    for x in entries:
        target=OUT/x['path']
        if not target.exists():
            tmp=target.with_suffix(target.suffix+'.assembled')
            with tmp.open('wb') as dst:
                for i in range((x['size']+BLOCK-1)//BLOCK):
                    with (part_dir(x)/f'{i:05d}.part').open('rb') as src:
                        while b:=src.read(1024*1024):dst.write(b)
            tmp.replace(target)
        expected=x.get('lfs',{}).get('oid') or ms[x['path']]['Sha256'];actual=digest(target)
        if actual!=expected or target.stat().st_size!=x['size']:raise ValueError('Official SHA mismatch '+x['path'])
        if not x.get('lfs'):
            b=target.read_bytes()
            if hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()!=x['oid']:raise ValueError('HF Git blob mismatch')
        manifest.append(dict(repo='Qwen/Qwen3-8B',revision=info['sha'],path=x['path'],bytes=x['size'],sha256=actual,official_lfs_sha256=x.get('lfs',{}).get('oid'),transport_url=url(x),transport_revision=ms[x['path']]['Revision']))
        print('Verified',x['path'],flush=True)
    (OUT/'download_manifest.json').write_text(json.dumps(manifest,indent=2));(P/'reports/model_download_completed.json').write_text(json.dumps(dict(status='completed',files=len(manifest),bytes=sum(x['bytes'] for x in manifest),verified=True)))
    print('ALL MODEL FILES VERIFIED',flush=True)
if __name__=='__main__':main()
