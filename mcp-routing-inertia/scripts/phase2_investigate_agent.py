"""Read-only public-source investigation. Downloaded code is never executed."""
import sys,json,urllib.request,shutil
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from routing_inertia.phase2.core import ROOT,dump,digest

out=ROOT/'data/metadata/phase2/agent_sources'; out.mkdir(parents=True,exist_ok=True)
manifest=[]
for repo in ['euyis1019/ACE-Router','eval-sys/mcpmark']:
    prefix=repo.replace('/','__')
    def get(url):
        req=urllib.request.Request(url,headers={'User-Agent':'public-research-provenance/1.0'})
        with urllib.request.urlopen(req,timeout=60) as f: return f.read()
    try:
        commit=json.loads(get(f'https://api.github.com/repos/{repo}/commits/HEAD'))['sha']
        tree=json.loads(get(f'https://api.github.com/repos/{repo}/git/trees/{commit}?recursive=1'))
        dump(out/(prefix+'_tree.json'),tree)
        paths=['README.md']+(['AceRouter/README.md','AceRouter/pyproject.toml'] if 'ACE' in repo else ['docs/mcp/filesystem.md','pyproject.toml','src/mcp_services/filesystem/state_manager.py'])
        paths += [r['path'] for r in tree.get('tree',[]) if r['type']=='blob' and ('filesystem/easy' in r['path']) and r['path'].endswith(('meta.json','task.md','verify.py'))][:5]
        for path in paths:
            url=f'https://raw.githubusercontent.com/{repo}/{commit}/{path}'
            try:
                p=out/(prefix+'__'+path.replace('/','__')); p.write_bytes(get(url)); manifest.append(dict(repo=repo,commit=commit,path=path,url=url,sha256=digest(p)))
            except Exception as e: manifest.append(dict(repo=repo,commit=commit,path=path,error=repr(e)))
    except Exception as e: manifest.append(dict(repo=repo,error=repr(e)))
dump(out/'manifest.json',manifest)
dump(out/'local_prerequisites.json',{k:shutil.which(k) for k in ['docker','node','npm','git','wsl']})
print('Saved public source manifest; no benchmark code executed.')
