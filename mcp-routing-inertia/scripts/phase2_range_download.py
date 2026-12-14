"""Same immutable official model, range requests to avoid stalled full-file transport."""
import concurrent.futures
import hashlib
import json
import pathlib
import time
import urllib.request
from phase2_download import DEST,metadata,fetch

def main():
    model=metadata('https://huggingface.co/api/models/Qwen/Qwen3-1.7B-GGUF','qwen_info.json')
    tree=metadata('https://huggingface.co/api/models/Qwen/Qwen3-1.7B-GGUF/tree/'+model['sha'],'qwen_tree.json')
    entry=next(x for x in tree if x['path']=='Qwen3-1.7B-Q8_0.gguf'); size=entry['size']; expected=entry.get('lfs',{}).get('oid')
    url='https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/resolve/'+model['sha']+'/'+entry['path']+'?download=true'
    target=DEST/entry['path']; chunks=DEST/'qwen_ranges'; chunks.mkdir(exist_ok=True); block=8*1024*1024
    def get(i):
        start=i*block; end=min(size,start+block)-1; path=chunks/f'{i:04d}.part'
        if path.exists() and path.stat().st_size==end-start+1: return path
        for attempt in range(5):
            try:
                req=urllib.request.Request(url,headers={'Range':f'bytes={start}-{end}','User-Agent':'Mozilla/5.0'})
                with urllib.request.urlopen(req,timeout=90) as r:
                    if r.status!=206 or not r.headers.get('Content-Range','').startswith(f'bytes {start}-'): raise ValueError('Server did not honor exact range')
                    with path.open('wb') as f:
                        while data:=r.read(65536): f.write(data)
                if path.stat().st_size!=end-start+1: raise ValueError('Incomplete range')
                if i%10==0: print('Range completed',i,flush=True)
                return path
            except Exception as e:
                with (DEST/'range_errors.jsonl').open('a',encoding='utf-8') as f: f.write(json.dumps(dict(part=i,attempt=attempt,error=repr(e)))+'\n')
                if attempt==4: raise
                time.sleep(2)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: parts=list(pool.map(get,range((size+block-1)//block)))
    combined=target.with_suffix('.assembled'); h=hashlib.sha256()
    with combined.open('wb') as f:
        for p in parts:
            with p.open('rb') as stream:
                while data:=stream.read(1024*1024): h.update(data); f.write(data)
    if expected and h.hexdigest()!=expected: raise ValueError('Official LFS digest mismatch')
    combined.replace(target)
    with (DEST/'downloads.jsonl').open('a',encoding='utf-8') as f: f.write(json.dumps(dict(url=url,model_revision=model['sha'],sha256=h.hexdigest(),official_lfs_sha256=expected,bytes=size,transport='parallel HTTP ranges; identical model condition'))+'\n')
    print('Model complete; official SHA256 verified',h.hexdigest(),flush=True)

if __name__=='__main__': main()
