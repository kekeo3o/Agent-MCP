"""Officially linked public MCPMark historical trajectories, fixed source run.

Only download data; never execute text or code in messages. This old release
must not be merged with current MCPMark Verified task/TSR numbers.
"""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import time
import urllib.request
ROOT=Path(__file__).resolve().parents[1];META=ROOT/'data/metadata/phase3/external';OUT=ROOT/'data/raw/phase3/mcpmark_logs';OUT.mkdir(parents=True,exist_ok=True)
info=json.loads((META/'mcpmark_logs_info.json').read_text(encoding='utf8'));rev=info['sha'];tree=json.loads((META/'mcpmark_filesystem_logs_tree.json').read_text(encoding='utf8'))
files=[x for x in tree if x['type']=='file' and x['path'].endswith(('messages.json','meta.json','summary.json'))]
def one(x):
    rel='/'.join(x['path'].split('/')[3:]);p=OUT/rel;p.parent.mkdir(parents=True,exist_ok=True);url=f'https://huggingface.co/datasets/Jakumetsu/mcpmark-trajectory-log/resolve/{rev}/{x["path"]}'
    if not p.exists():
        for i in range(4):
            try:
                with urllib.request.urlopen(url,timeout=30) as f:b=f.read()
                if len(b)!=x['size']:raise ValueError('Size mismatch')
                p.write_bytes(b);break
            except Exception:
                if i==3:raise
                time.sleep(2)
    return dict(url=url,revision=rev,path=str(p.relative_to(ROOT)),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:manifest=list(pool.map(one,files))
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2));print('Public trajectory files',len(manifest),flush=True)
for p in sorted(OUT.glob('*/messages.json'))[:1]:
    d=json.loads(p.read_text(encoding='utf8'));print('sample',p.parent.name,'type',type(d).__name__,'keys',list(d)[:8] if isinstance(d,dict) else 'list');print(str(d)[:2000])
