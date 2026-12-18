"""Keep sensitive Qwen no-tool text on this machine. Retain original ledger digests.
No access to services. Only the designated response text and matched text span are withheld.
"""
from .common import HERE,lock,read,freeze,sha,signature,json,lines

MASK='[S2 content withheld locally]'
DEST='redacted'
def project(key,obj):
    if key.startswith('requests/'):
        assert obj['request']['model']=='Qwen4-35B-A3B' and 'tools' not in obj['request']
        assert len(obj['response']['choices'])==1
        msg=obj['response']['choices'][0]['message']
    else:
        assert key.startswith('runs/') and not obj['events'] and obj['server'] is None
        msg=obj['history'][-1]
    assert msg['role']=='assistant' and not msg.get('tool_calls') and msg['content']
    msg['content']=MASK
    return obj

def build():
    from . import score
    doc={'files':{},'codes':{}}
    ignore=[]
    orig={r['rid']:r['sha'] for r in lines(HERE/'ledger.jsonl') if r['event']=='return'}
    done={r['id']:r['trace'] for r in lines(HERE/'completed.jsonl')}
    for r in score.collect():
        if r['module']!='S2' or r['model']!='Qwen4-35B-A3B' or not r['public_text']:continue
        uid=r['id']
        path=r['evidence']
        t=read(HERE/path)
        rid,=t['api']
        assert r['valid'] and r['probe'] in ('review','wait')
        for f,digest in [(path,done[uid]),('requests/'+rid+'.json',orig[rid])]:
            old=read(HERE/f)
            assert signature(old)==digest
            new=project(f,old)
            doc['files'][f]=dict(original=digest,shared=signature(new))
            freeze(HERE/DEST/f,new)
            ignore.append('/'+f)
        doc['codes'][uid]=dict(probe=r['probe'],ask=r['ask'],version=t['version'])
    assert len(doc['codes'])==86
    freeze(HERE/DEST/'map.json',doc)
    freeze(HERE/'.gitignore',('# Original Qwen S2 text stays local. See redacted/map.json.\n'+'\n'.join(sorted(ignore))+'\n').encode())

def mapping(root):
    path=root/DEST/'map.json'
    if not path.exists():return dict(files={},codes={})
    info=read(path)
    paths=set()
    assert len(info['codes'])==86
    for uid,c in info['codes'].items():
        assert len(uid)==16 and all(v in '0123456789abcdef' for v in uid)
        assert c['version'] in (0,1) and c['probe'] in ('review','wait')
        tok=uid+'-'+str(c['version'])
        paths.update(['runs/'+tok+'.json','requests/'+tok+'-0.json'])
    assert paths==set(info['files'])
    for key,pair in info['files'].items():
        public=read(root/DEST/key)
        assert signature(public)==pair['shared'] and project(key,public)==read(root/DEST/key)
        if (root/key).exists():
            private=read(root/key)
            assert signature(private)==pair['original'] and signature(project(key,private))==pair['shared']
    return info

def paths(root,group,info):
    out={x.stem:x for x in (root/group).glob('*.json')}
    for key in info['files']:
        if key.startswith(group+'/'):
            item=root/DEST/key
            out[item.stem]=item
    return out

def original(info,key,digest):
    if key not in info['files']:return digest
    pair=info['files'][key]
    assert digest==pair['shared']
    return pair['original']

def blinded(rows,recovered):
    from . import score
    info=mapping(HERE)
    indexed={r['id']:r for r in rows}
    recovered_by_id={r['id']:r for r in recovered}
    tasks={c['id']:c for c in score.rows() if c['id'] in info['codes']}
    for uid,c in info['codes'].items():
        task=tasks[uid]
        assert task['model']=='Qwen4-35B-A3B' and task['module']=='S2'
        attempts=[]
        for v in range(c['version']+1):
            key=f'runs/{uid}-{v}.json'
            attempts.append(read(HERE/DEST/key if key in info['files'] else HERE/key))
        r=score.project_row(task,attempts)
        assert r['public_text']==MASK
        r.update(probe=c['probe'],ask=c['ask'],step='',evidence=DEST+'/'+key)
        current=indexed[uid]
        if (HERE/key).exists():
            assert all(v==current[k] for k,v in r.items() if k not in ('step','public_text','evidence'))
        current.update(r)
        rep=recovered_by_id[uid]
        assert rep['public_text']==MASK and rep['evidence']==key
        rep['evidence']=DEST+'/'+key
    return len(info['codes'])

if __name__=='__main__':
    with lock():build()
