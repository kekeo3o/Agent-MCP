"""Read only public artifacts of NCUser. Do not import or run downloaded code."""
from pathlib import Path
import hashlib, json
from urllib.request import urlopen,Request
from concurrent.futures import ThreadPoolExecutor
from check import HERE,CACHE
REV='ffcd4f35ad89097cf48c559d330c331f232c3824'
REF='https://raw.githubusercontent.com/holi-lab/NCUser/'+REV+'/multiwoz_env/'
OUT=CACHE/'nc'
INDEX=CACHE/'ncindex.json'


def get(path):
    out=OUT/Path(path).name
    if not out.exists():
        out.write_bytes(urlopen(REF+path,timeout=60).read())
    d=out.read_bytes()
    blob=hashlib.sha1(b'blob %d\0'%len(d)+d).hexdigest()
    assert blobs['multiwoz_env/'+path]==blob
    return path,blob


if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    if not INDEX.exists():
        INDEX.write_bytes(urlopen(Request('https://api.github.com/repos/holi-lab/NCUser/git/trees/'+REV+'?recursive=1',headers={'User-Agent':'research'}),timeout=65).read())
    s=json.loads(INDEX.read_bytes())
    assert s['sha']==REV
    blobs={i['path']:i['sha'] for i in s['tree']}
    sub=blobs['multiwoz_env/goal_list']
    index=CACHE/'nc_goal_index.json'
    if not index.exists():
        index.write_bytes(urlopen(Request('https://api.github.com/repos/holi-lab/NCUser/git/trees/'+sub+'?recursive=1',headers={'User-Agent':'research'}),timeout=70).read())
    branch=json.loads(index.read_bytes())
    assert not branch.get('truncated') and branch['sha']==sub
    assert all(blobs['multiwoz_env/goal_list/'+x['path']]==x['sha'] for x in branch['tree'])
    paths=['goal_list/test_goal_list.json','goal_list/train_goal_list.json','success_rate_eval.py','eval.py',
           'multiwoz_user.py','run_dialogue_simulation.sh','goal_align_new.py','apis.py']
    with ThreadPoolExecutor(3) as pool:
        hashes=dict(pool.map(get,paths))
    (HERE/'nc_lock.json').write_text(json.dumps(dict(revision=REV,blobs=hashes),indent=2)+'\n',encoding='utf8')
