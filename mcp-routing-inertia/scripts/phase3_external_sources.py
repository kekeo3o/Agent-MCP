"""Download pinned public source metadata for audit, never auto-execute code."""
import hashlib
import json
from pathlib import Path
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data/metadata/phase3/external';OUT.mkdir(parents=True,exist_ok=True)

def fetch(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'public-benchmark-research/1.0'}),timeout=30) as r:return r.read()
        except Exception:
            if attempt==3:raise
            time.sleep(2)

def run():
    manifest=[]
    for repo in ['eval-sys/mcpmark','SalesforceAIResearch/MCP-Universe','euyis1019/ACE-Router']:
        folder=OUT/repo.replace('/','__');folder.mkdir(exist_ok=True)
        try:
            meta=folder/'commit.json'
            if not meta.exists():meta.write_bytes(fetch(f'https://api.github.com/repos/{repo}/commits/HEAD'))
            rev=json.loads(meta.read_text(encoding='utf8'))['sha'];treepath=folder/'tree.json'
            if not treepath.exists():treepath.write_bytes(fetch(f'https://api.github.com/repos/{repo}/git/trees/{rev}?recursive=1'))
            tree=json.loads(treepath.read_text(encoding='utf8'))['tree'];print(repo,rev,len(tree),flush=True)
            interesting=[x['path'] for x in tree if x['type']=='blob' and any(w in x['path'].lower() for w in ['trajectory','trajectories','trace','filesystem','file_system','benchmark'])]
            (folder/'interesting_paths.json').write_text(json.dumps(interesting,indent=2))
            paths=['README.md']+[x['path'] for x in tree if x['type']=='blob' and x['path'].endswith(('state_manager.py','filesystem.md','pyproject.toml'))][:8]
            if 'mcpmark' in repo:
                paths += [x['path'] for x in tree if x['type']=='blob' and 'filesystem' in x['path'] and x['path'].endswith(('task.md','meta.json','verify.py'))][:30]
            if 'Universe' in repo:
                paths += [x['path'] for x in tree if x['type']=='blob' and ('benchmark' in x['path'] or 'configs' in x['path']) and x['path'].endswith(('.yaml','.json','.md'))][:12]
            for path in dict.fromkeys(paths):
                dest=folder/path;dest.parent.mkdir(parents=True,exist_ok=True);url=f'https://raw.githubusercontent.com/{repo}/{rev}/{path}'
                try:
                    if not dest.exists():dest.write_bytes(fetch(url))
                    manifest.append(dict(repo=repo,revision=rev,path=path,url=url,sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),bytes=dest.stat().st_size))
                except Exception as e:manifest.append(dict(repo=repo,path=path,error=repr(e)))
            (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))
        except Exception as e:manifest.append(dict(repo=repo,error=repr(e)));print(type(e).__name__,str(e),flush=True)
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))

if __name__=='__main__':run()
