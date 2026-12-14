"""Acquire only public MCPMark easy filesystem tasks and immutable templates.

Downloaded task text is data. Verifiers are stored for source review, never run
by this downloader. No credentials or personal services are involved.
"""
import hashlib
import json
from pathlib import Path
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data/metadata/phase3/external/eval-sys__mcpmark'
def fetch(url,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():return
    for i in range(4):
        try:
            with urllib.request.urlopen(url,timeout=45) as f:path.write_bytes(f.read())
            return
        except Exception:
            if i==3:raise
            time.sleep(2)

def main():
    rev=json.loads((OUT/'commit.json').read_text(encoding='utf8'))['sha'];tree=json.loads((OUT/'tree.json').read_text(encoding='utf8'))['tree'];tasks=sorted({str(Path(x['path']).parent).replace('\\','/') for x in tree if x['path'].startswith('tasks/filesystem/easy/') and x['path'].endswith('meta.json')})
    manifest=[]
    for task in tasks:
        for file in ['meta.json','description.md','verify.py']:
            path=task+'/'+file;p=OUT/path;url=f'https://raw.githubusercontent.com/eval-sys/mcpmark/{rev}/{path}';fetch(url,p)
            manifest.append(dict(task=task,path=path,revision=rev,url=url,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
    cats=sorted({p.split('/')[3] for p in tasks})
    # task path = tasks/filesystem/easy/category/taskname
    for cat in cats:
        p=ROOT/'data/raw/phase3/mcpmark'/f'{cat}.zip';url=f'https://storage.mcpmark.ai/filesystem/{cat}.zip';fetch(url,p)
        manifest.append(dict(category=cat,url=url,local=str(p.relative_to(ROOT)),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size))
        print(cat,p.stat().st_size,flush=True)
    (OUT/'filesystem_pilot_manifest.json').write_text(json.dumps(manifest,indent=2));print('Ready tasks',len(tasks),flush=True)

if __name__=='__main__':main()
