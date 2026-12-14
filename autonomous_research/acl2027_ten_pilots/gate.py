"""Verify the ten initial groups via a full state replay before rotation."""
from .runner import *
def check():
    verify()
    rows=cases()
    v1=[json.loads(s) for s in (RUN/'engineering_v1/prior_cases.jsonl').read_bytes().splitlines()]
    assert [{**c,"uid":None} for c in v1]==[{**c,"uid":None} for c in rows]
    first=rows[:40]
    assert Counter(c['d'] for c in first)==Counter({d:4 for d in DIRS})
    out=[]
    for c in first:
        t=load(result_path(c))
        assert t['uid']==c['uid'] and not t['error'] and 1<=len(t['api'])<=6
        assert replay(c,t)==t['metrics']
        for a in t['api']:
            req=a['request']
            assert req['model']==CONFIG['model']
            for m in req['messages']:
                if m['role']=='tool': assert 'snapshot' not in m["content"]
        if "writer" in c:
            assert t['api'][1]['request']['messages']==[dict(role='user',content=c['messages'][0]['content'].replace('{summary}',t['summary']))]
        out.append(dict(d=c['d'],uid=t['uid'],stop=t['stop'],events=len(t['events']),requests=len(t['api'])))
    put(RUN/'gate.json',dict(same_cases=True,replayed=out))
    print('10 quartets replayed. Cases unchanged between versions.',flush=True)
if __name__=="__main__":check()
