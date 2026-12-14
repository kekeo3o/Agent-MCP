"""Official Qwen ModelScope transport, pinned files matched to HF revision.

No model substitution. Every weight SHA must match the official locked HF LFS
SHA; every small file also checks the locked HF git blob. No auth/proxy changes.
"""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import subprocess
import time

root=Path.home()/'txk';project=root/'projects/mcp-routing-inertia/phase3';out=root/'models/qwen/qwen3-8b';out.mkdir(exist_ok=True,parents=True)
hf=json.loads((project/'configs/qwen8b_hf_tree.json').read_text());ms=json.loads((project/'configs/qwen8b_modelscope_files.json').read_text())['Data']['Files'];by={x['Path']:x for x in ms};rev=json.loads((project/'configs/qwen8b_hf_info.json').read_text())['sha']
entries=[x for x in hf if x['type']=='file' and (x['path'].endswith(('.safetensors','.json','.txt','.model','.jinja','.md')) or x['path']=='LICENSE')]
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def one(x):
    name=x['path'];m=by[name];expected=x.get('lfs',{}).get('oid') or m['Sha256']
    if x.get('lfs') and expected!=m['Sha256']:raise ValueError('Different official-source weights; never silently substitute')
    url=f'https://modelscope.cn/models/Qwen/Qwen3-8B/resolve/{m["Revision"]}/{name}'
    target=out/name;target.parent.mkdir(exist_ok=True,parents=True);partial=target.with_suffix(target.suffix+'.partial')
    if not target.exists():
        result=subprocess.run(['curl','-fL','--connect-timeout','15','--max-time','3600','--retry','3','--retry-delay','2','--continue-at','-',url,'-o',str(partial)],stdout=subprocess.PIPE,stderr=(project/'logs'/('modelscope_'+name.replace('/','_')+'.log')).open('a'))
        if result.returncode:raise RuntimeError('Public curl download failed '+name+' exit '+str(result.returncode))
        if partial.stat().st_size!=x['size'] or sha(partial)!=expected:raise ValueError('Official content hash mismatch '+name)
        partial.replace(target)
    actual=sha(target)
    if target.stat().st_size!=x['size'] or actual!=expected:raise ValueError('Existing model file mismatch')
    if not x.get('lfs'):
        content=target.read_bytes();blob=hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest()
        if blob!=x['oid']:raise ValueError('Small-file HF git blob mismatch '+name)
    print('Verified',name,x['size'],flush=True)
    return dict(repo='Qwen/Qwen3-8B',revision=rev,path=name,bytes=x['size'],sha256=actual,official_lfs_sha256=x.get('lfs',{}).get('oid'),url='https://huggingface.co/Qwen/Qwen3-8B/resolve/'+rev+'/'+name,transport_url=url,transport_file_revision=m['Revision'],transport_official_modelscope_sha256=m['Sha256'])
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:manifest=list(pool.map(one,entries))
(out/'download_manifest.json').write_text(json.dumps(manifest,indent=2));(project/'reports/model_download_completed.json').write_text(json.dumps(dict(status='completed',model=str(out),official_hf_revision=rev,files=len(manifest),total_bytes=sum(x['bytes'] for x in manifest),sha_verified=True,finished_unix=time.time()),indent=2))
print('ALL OFFICIAL MODEL BYTES VERIFIED',flush=True)
