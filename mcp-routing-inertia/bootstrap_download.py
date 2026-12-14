"""Public, read-only HTTP downloads. Never execute downloaded artifacts."""
import hashlib
import json
import pathlib
import urllib.request
import time
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parent
RAW = ROOT / 'data/raw'
RAW.mkdir(parents=True, exist_ok=True)

def get(url, target):
    target = RAW / target
    if target.exists():
        return target
    print('GET', url, flush=True)
    req = urllib.request.Request(url, headers={'User-Agent':'routing-inertia-research/0.1'})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = r.read()
            break
        except Exception as e:
            with (RAW/'download_errors.jsonl').open('a',encoding='utf-8') as f:
                f.write(json.dumps(dict(url=url,attempt=attempt,error=repr(e)))+'\n')
            if attempt==3: raise
            time.sleep(2)
    target.write_bytes(data)
    with (RAW/'downloads.jsonl').open('a', encoding='utf-8') as f:
        f.write(json.dumps(dict(url=url, file=target.name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(), downloaded_at=datetime.now(timezone.utc).isoformat()))+'\n')
    return target

def main():
    for repo, tag in [('ScaleAI/MCP-Atlas','atlas'),('mangopy/ToolRet-Queries','toolret_queries'),('mangopy/ToolRet-Tools','toolret_tools')]:
        p = get('https://huggingface.co/api/datasets/'+repo, tag+'_info.json')
        meta=json.loads(p.read_text(encoding='utf-8'))
        print(tag, 'revision',meta.get('sha'), 'files', [x['rfilename'] for x in meta.get('siblings',[])], flush=True)
        for x in meta.get('siblings',[]):
            name=x['rfilename']
            if name.endswith(('.parquet','.json','.jsonl','.csv','.tsv')) or name=='README.md':
                get('https://huggingface.co/datasets/'+repo+'/resolve/'+meta['sha']+'/'+name,tag+'__'+name.replace('/','__'))
    p=get('https://api.github.com/gists/d0272d41ea395376233f1617a3988860','gist_info.json')
    m=json.loads(p.read_text(encoding='utf-8'))
    for name,f in m['files'].items():
        get(f['raw_url'],'schema__'+name)
    # Current gist deleted the schemas. Recover the author's authentic historical snapshot.
    p=get('https://api.github.com/gists/d0272d41ea395376233f1617a3988860/259f677da2a46a3c8abbb50bed6fc28c96340ec4','gist_259f677da2a46a3c8abbb50bed6fc28c96340ec4.json')
    f=json.loads(p.read_text(encoding='utf-8'))['files']['list-tools.json']
    get(f['raw_url'],'schema__list-tools.json')
    for repo,tag in [('scaleapi/mcp-atlas','atlas_repo'),('mangopy/tool-retrieval-benchmark','toolret_repo')]:
        p=get('https://api.github.com/repos/'+repo+'/commits/HEAD',tag+'_commit.json')
        sha=json.loads(p.read_text(encoding='utf-8'))['sha']
        get('https://raw.githubusercontent.com/'+repo+'/'+sha+'/README.md',tag+'_README.md')
    get('https://huggingface.co/BAAI/bge-small-en-v1.5/raw/main/README.md','bge_README.md')
    p=get('https://huggingface.co/api/models/BAAI/bge-small-en-v1.5','bge_info.json')
    b=json.loads(p.read_text(encoding='utf-8'))
    for name in ['config.json','model.safetensors','tokenizer.json','tokenizer_config.json','special_tokens_map.json','vocab.txt']:
        get('https://huggingface.co/BAAI/bge-small-en-v1.5/resolve/'+b['sha']+'/'+name,'bge__'+name)

if __name__=='__main__': main()
