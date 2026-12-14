"""Fetch pinned public trajectory candidates; data only, no downloaded code execution."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import time
import urllib.request

root=Path(__file__).resolve().parents[1];meta=root/'data/metadata/phase3/external'
def one(repo,entry,revision):
    destination=root/'data/raw/phase3/external_candidates'/repo.replace('/','__')/entry['path']
    assert destination.resolve().is_relative_to((root/'data/raw/phase3/external_candidates').resolve())
    destination.parent.mkdir(parents=True,exist_ok=True)
    url=f"https://huggingface.co/datasets/{repo}/resolve/{revision}/{entry['path']}"
    if not destination.exists():
        # Small files use ordinary responses; large trace file uses resumable ranges.
        size=entry['size'];block=8*1024*1024;directory=destination.with_suffix('.ranges');directory.mkdir(exist_ok=True)
        def part(index):
            start=index*block;end=min(size,start+block)-1;path=directory/f'{index:05d}.part'
            if path.exists() and path.stat().st_size==end-start+1:return
            for attempt in range(5):
                try:
                    headers={'Range':f'bytes={start}-{end}'} if size>block else {}
                    with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=60) as response:
                        if size>block and (response.status!=206 or not response.headers.get('Content-Range','').startswith(f'bytes {start}-{end}/')):raise ValueError('Exact public range not honored')
                        content=response.read(end-start+2)
                    assert len(content)==end-start+1
                    temp=path.with_suffix('.partial');temp.write_bytes(content);temp.replace(path);return
                except Exception:
                    if attempt==4:raise
                    time.sleep(1)
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(part,range((size+block-1)//block)))
        temp=destination.with_suffix('.assembled')
        with temp.open('wb') as stream:
            for index in range((size+block-1)//block):
                with (directory/f'{index:05d}.part').open('rb') as source:
                    while data:=source.read(1024*1024):stream.write(data)
        temp.replace(destination)
    assert destination.stat().st_size==entry['size']
    with destination.open('rb') as stream:checksum=hashlib.file_digest(stream,'sha256').hexdigest()
    if entry.get('lfs'):assert checksum==entry['lfs']['oid']
    else:
        data=destination.read_bytes();assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==entry['oid']
    print('VERIFIED public data',repo,entry['path'],entry['size'],flush=True)
    return dict(repo=repo,revision=revision,path=str(destination.relative_to(root)),sha256=checksum,bytes=entry['size'],url=url)

def main():
    jobs=[]
    for repo in ['TokenWasteGroup/DynamicMCPBench','Shuibai12138/mcp-universe-trajectories']:
        folder=meta/repo.replace('/','__');revision=json.loads((folder/'info.json').read_text(encoding='utf8'))['sha'];tree=json.loads((folder/'tree.json').read_text(encoding='utf8'))
        for entry in tree:
            if entry['type']!='file':continue
            name=entry['path']
            selected=name in ['README.md','specs.jsonl','traces.jsonl'] if 'Dynamic' in repo else (name in ['README.md','data/train.jsonl','_summary.json'] or name.startswith('trajectories/') or name.startswith('raw/'))
            if selected:jobs.append((repo,entry,revision))
    records=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        futures=[pool.submit(one,*job) for job in jobs]
        for future in concurrent.futures.as_completed(futures):
            try:records.append(future.result())
            except Exception as exc:records.append(dict(error=repr(exc)))
            (root/'data/raw/phase3/external_candidates/manifest.json').write_text(json.dumps(records,indent=2))
    print('Fetched candidate files',len(records),'errors',sum('error' in x for x in records),flush=True)
if __name__=='__main__':main()
