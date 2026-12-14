"""Natural exact visible prefixes across different Retail tasks in the same published model."""
from collections import defaultdict,Counter
from itertools import combinations
import json,hashlib,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'revision'))
from approval_view import WRITES


def sha(x):
    return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True).encode()).hexdigest()


def view(m):
    return (m['role'],m.get('content'),[(c['name'],c.get('arguments')) for c in m.get('tool_calls') or []],
            m.get('error'))


def main():
    files=json.loads((HERE/'events.json').read_bytes())['sources']
    common=[]
    key_cases=[]
    for idx,source in enumerate(files):
        data=json.loads((HERE.parent/'.cache/retail'/(source['blob']+'.json')).read_bytes())
        targets={t['id']:sha([(a['name'],a['arguments']) for a in t['evaluation_criteria']['actions'] if a['name'] in WRITES]) for t in data['tasks']}
        records=defaultdict(list)
        for sim in data['simulations']:
            h=sim['messages']
            t=sim['task_id']
            first=next((j for j,m in enumerate(h) if m['role']=='user'),None)
            if first is not None:
                records[sha(list(map(view,h[:first+1])))].append((t,sim['trial'],h))
            if t in ('0','1'):
                calls=[(i,c) for i,m in enumerate(h) for c in (m.get('tool_calls') or []) if c['name']=='exchange_delivered_order_items']
                assert len(calls)==1
                k,c=calls[0]
                y=next(m for m in h if m.get('id')==c['id'])
                key_cases.append(dict(archive=idx,task=t,trial=sim['trial'],write=k,count=len(c['arguments']['item_ids']),
                    error=y['error'],reward=sim['reward_info']['reward'],initial=sha(list(map(view,h[:first+1])))))
        for initial,episodes in records.items():
            for (a,ta,x),(b,tb,y) in combinations(episodes,2):
                if a==b or targets[a]==targets[b]:continue
                n=0
                for xm,ym in zip(x,y):
                    if view(xm)!=view(ym):break
                    n+=1
                h=x[:n]
                rows=[m for m in h if m['role']=='tool']
                common.append(dict(archive=idx,task_a=a,trial_a=ta,task_b=b,trial_b=tb,common=n,initial=initial,
                    prefix=sha(list(map(view,h))),user_turns=sum(m['role']=='user' for m in h),receipts=len(rows),
                    error_receipts=sum(bool(m['error']) for m in rows),
                    write_proposals=sum(c['name'] in WRITES for m in h for c in m.get('tool_calls') or [])))
    overall=Counter(tuple(sorted((int(z['task_a']),int(z['task_b'])))) for z in common)
    print(len(common),len(overall),Counter(z['receipts'] for z in common),Counter(z['write_proposals'] for z in common))
    print(overall.most_common(12))
    print(Counter((r['task'],r['count'],r['error'],r['reward']) for r in key_cases))
    out=dict(different_reference_writes_matching_prefixes=common,keyboard=key_cases)
    (HERE/'twins.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
