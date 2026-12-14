"""Census of proposals after explicit simulator rejections (tau2 Retail)."""
from collections import Counter
from pathlib import Path
import sys,json,hashlib
from concurrent.futures import ThreadPoolExecutor
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'revision'))
from approval_view import raw_data, MANIFEST, WRITES
CACHE=HERE.parent/'.cache'/'retail'


def source(idx):
    CACHE.mkdir(exist_ok=True)
    spec=MANIFEST['candidates'][idx]
    path=CACHE/(spec['blob_sha1']+'.json')
    if not path.exists():
        data=raw_data(spec)
        path.write_bytes(data)
    data=path.read_bytes()
    assert hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()==spec['blob_sha1']
    return json.loads(data)['simulations']


def collect(idx):
    out=[]
    counts=Counter()
    for run in source(idx):
        messages=run['messages']
        lookup={m['id']:(k,m) for k,m in enumerate(messages) if m['role']=='tool'}
        calls=[(k,c) for k,m in enumerate(messages) if m['role']=='assistant' for c in (m.get('tool_calls') or [])]
        for k,c in calls:
            if c['name'] not in WRITES:continue
            counts['proposals']+=1
            if c['id'] not in lookup:
                counts['missing']+=1
                continue
            j,response=lookup[c['id']]
            assert j>k
            literal=response['content'].lower().startswith("error")
            flag=response['error']
            counts['flags']+=int(flag)
            counts['literal']+=int(literal)
            if not (flag or literal):continue
            counts['rejected']+=1
            nexts=[(m,d) for m,d in calls if m>j and d['name'] in WRITES]
            record=dict(idx=idx,task=run['task_id'],trial=run['trial'],proposal=k,response=j,action=c['name'],
                        error_flag=flag,error_literal=literal,episode_reward=run['reward_info']['reward'],retry=False)
            if nexts:
                m,d=nexts[0]
                before=c['arguments']
                after=d['arguments']
                diff=sorted(a for a in set(before)|set(after) if before.get(a)!=after.get(a))
                record.update(retry=True,next_message=m,next_action=d['name'],same_op=d['name']==c['name'],
                      same_order=before.get('order_id')==after.get('order_id'),changed=diff,
                      user_between=any(t['role']=='user' for t in messages[j+1:m]))
                if d['id'] in lookup:
                    reply=lookup[d['id']][1]
                    record.update(next_rejected=bool(reply['error'] or reply['content'].lower().startswith('error')))
            out.append(record)
    return counts,out


if __name__=='__main__':
    with ThreadPoolExecutor(2) as pool:
        res=list(pool.map(collect,range(5)))
    events=[e for _,v in res for e in v]
    pack=dict(commit=MANIFEST['commit'],sources=[dict(path=spec['path'],blob=spec['blob_sha1'],counts=c) for spec,(c,_) in zip(MANIFEST['candidates'],res)],events=events)
    (HERE/'events.json').write_text(json.dumps(pack,indent=2)+'\n',encoding='utf8')
    print(sum((c for c,_ in res),Counter()))
    print(Counter((r['retry'],r.get('same_op'),r.get('user_between'),tuple(r.get('changed',[]))) for r in events))
