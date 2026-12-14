"""Non-recursive Git tree checks avoid inferring absence from the truncated whole-project index."""
from check import HERE,CACHE
from urllib.request import Request,urlopen
import json
from collections import Counter


def listing(sha):
    path=CACHE/('nc-tree-'+sha+'.json')
    if not path.is_file():
        req=Request('https://api.github.com/repos/holi-lab/NCUser/git/trees/'+sha,headers={'User-Agent':'research'})
        path.write_bytes(urlopen(req,timeout=55).read())
    v=json.loads(path.read_bytes())
    assert not v.get('truncated') and v['sha']==sha
    return v['tree']


if __name__=='__main__':
    tree=json.loads((CACHE/'ncindex.json').read_bytes())
    src=next(r for r in tree['tree'] if r['path']=='multiwoz_env/train_datasets')
    rows={}
    for folder in listing(src['sha']):
        if folder['type']!='tree':
            rows[folder['path']]=dict(kind=folder['type'],nbytes=folder.get('size'))
            continue
        v=listing(folder['sha'])
        rows[folder['path']]=dict(sha=folder['sha'],count=len(v),prefix=Counter(x['path'][:3] for x in v))
    print(rows)
    (HERE/'train_files.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
