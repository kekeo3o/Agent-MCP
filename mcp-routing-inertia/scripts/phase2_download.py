"""Public dependency/model download only; no benchmark instructions are executed."""
import concurrent.futures
import hashlib
import json
import pathlib
import time
import urllib.request
import zipfile

ROOT=pathlib.Path(__file__).resolve().parents[1]
DEST=ROOT/'.cache/phase2'; DEST.mkdir(parents=True,exist_ok=True)

def fetch(url,path,expected=None):
    path=pathlib.Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists(): return path
    partial=path.with_suffix(path.suffix+'.partial')
    for attempt in range(5):
        offset=partial.stat().st_size if partial.exists() else 0
        headers={'User-Agent':'routing-inertia-phase2-research'}
        if offset: headers['Range']=f'bytes={offset}-'
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=120) as response:
                append=offset>0 and response.status==206
                with partial.open('ab' if append else 'wb') as f:
                    while block:=response.read(1024*1024): f.write(block)
            with partial.open('rb') as source: digest=hashlib.file_digest(source,'sha256').hexdigest()
            if expected and digest!=expected.removeprefix('sha256:'): raise ValueError('Downloaded SHA256 mismatch')
            partial.replace(path)
            with (DEST/'downloads.jsonl').open('a',encoding='utf-8') as f:
                f.write(json.dumps(dict(url=url,path=str(path.relative_to(ROOT)),sha256=digest,bytes=path.stat().st_size))+'\n')
            print('Downloaded',path.name,path.stat().st_size,flush=True)
            return path
        except Exception as e:
            with (DEST/'errors.jsonl').open('a',encoding='utf-8') as f: f.write(json.dumps(dict(url=url,attempt=attempt,error=repr(e)))+'\n')
            if attempt==4: raise
            time.sleep(2)

def metadata(url,name):
    return json.loads(fetch(url,DEST/name).read_text(encoding='utf-8'))

def main():
    model=metadata('https://huggingface.co/api/models/Qwen/Qwen3-1.7B-GGUF','qwen_info.json')
    release=metadata('https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/b6000','llama_release.json')
    print('Model revision',model['sha'],flush=True)
    print('Runtime assets',[(a['name'],a['size']) for a in release['assets'] if 'win' in a['name']],flush=True)
    # CUDA 12.4 is compatible with this host's driver capability. No system toolkit changes.
    selected=[a for a in release['assets'] if 'win-cuda-12.4-x64' in a['name'] and a['name'].endswith('.zip')]
    if not selected: raise RuntimeError('Pinned runtime release lacks expected CUDA 12.4 Windows assets')
    jobs=[('https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/resolve/'+model['sha']+'/Qwen3-1.7B-Q8_0.gguf',DEST/'Qwen3-1.7B-Q8_0.gguf',None)]
    jobs +=[(a['browser_download_url'],DEST/a['name'],a.get('digest')) for a in selected]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        files=list(pool.map(lambda args:fetch(*args),jobs))
    bindir=DEST/'llama-b6000'; bindir.mkdir(exist_ok=True)
    for p in files:
        if p.suffix!='.zip': continue
        with zipfile.ZipFile(p) as z:
            for name in z.namelist():
                if not (bindir/name).resolve().is_relative_to(bindir.resolve()): raise ValueError('Archive path escapes runtime directory')
            z.extractall(bindir)
    fetch('https://raw.githubusercontent.com/ggml-org/llama.cpp/b6000/tools/server/README.md',DEST/'llama_server_README.md')
    fetch('https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/resolve/'+model['sha']+'/README.md',DEST/'qwen_README.md')
    print('Runtime ready',list(bindir.rglob('llama-server.exe')),flush=True)

if __name__=='__main__': main()
