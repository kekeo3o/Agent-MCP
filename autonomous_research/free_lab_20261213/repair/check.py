"""Review of the payment changes and controls. Counts refer to frozen historical episodes."""
import json,hashlib
from collections import Counter
from pathlib import Path
from urllib.request import urlopen
HERE=Path(__file__).resolve().parent
BANK=HERE.parent/'.cache/retail'
NOW='d92229001ad574251e4696545abcae1e74c3edaf'


def read(file):
    return json.loads(file.read_bytes())


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def latest():
    files={}
    for k in ['data/tau2/domains/retail/tasks.json','data/tau2/domains/retail/policy.md','src/tau2/domains/retail/tools.py']:
        dest=BANK/(NOW+'-'+Path(k).name)
        if not dest.exists():
            dest.write_bytes(urlopen('https://raw.githubusercontent.com/sierra-research/tau2-bench/'+NOW+'/'+k,timeout=30).read())
        files[k]=hashlib.sha256(dest.read_bytes()).hexdigest()
    return read(BANK/(NOW+'-tasks.json')),files


def main():
    records=read(HERE/'events.json')
    fresh,files=latest()
    inputs=[read(BANK/(s['blob']+'.json')) for s in records['sources']]
    tasks=[d['tasks'] for d in inputs]
    assert all(len(d['simulations'])==456 for d in inputs)
    def find(ts,tid):
        return next(t for t in ts if str(t['id'])==str(tid))
    versions={}
    for tid in [10,11,12,13,82,83,100]:
        x,y=find(tasks[0],tid),find(fresh,tid)
        assert all(find(t,tid)==x for t in tasks)
        def refunds(t):
            return [(a['name'],a['arguments']) for a in t['evaluation_criteria']['actions'] if 'return' in a['name']]
        versions[tid]={'same_private_instructions':x['user_scenario']['instructions']==y['user_scenario']['instructions'],
                       'same_reference_return_calls':refunds(x)==refunds(y)}
    events=records['events']
    strict=[(i,r) for i,r in enumerate(events) if r['retry'] and r['same_op'] and r['same_order'] and not r['user_between']]
    # Manual decisions by archive,event index. "queries" does not imply disagreement.
    post={34:'thanks',95:'reasks',96:'objects',102:'objects',106:'objects',117:'objects',118:'objects',
          121:'objects',122:'objects',123:'objects',128:'objects',130:'thanks',132:'reasks'}
    annotated=[]
    for i,r in strict:
        if r['changed']!=['payment_method_id']:continue
        sim=next(s for s in inputs[r['idx']]['simulations'] if s['task_id']==r['task'] and s['trial']==r['trial'])
        h=sim['messages']
        a,b=r['proposal'],r['next_message']
        assert not r['next_rejected'] and b==a+2 and len(h[a]['tool_calls'])==len(h[b]['tool_calls'])==1
        old,new=[h[k]['tool_calls'][0]['arguments'] for k in (a,b)]
        result=json.loads(h[b+1]['content'])
        assert result['status']=='return requested' and result['return_payment_method_id']==new['payment_method_id']
        assert result['return_items']==sorted(new['item_ids']) and old['item_ids']==new['item_ids']
        assert h[a+1]['error'] and h[a+1]['id']==h[a]['tool_calls'][0]['id']
        assert h[b+1]['id']==h[b]['tool_calls'][0]['id']
        row=dict(event=i,archive=r['idx'],task=r['task'],trial=r['trial'],proposal=a,registered=b+1,
                 reward=r['episode_reward'],change=[s['payment_method_id'].rsplit('_',1)[0] for s in [old,new]],
                 explicit_fallback_before=i==34,post_user=post[i],hashes=list(map(digest,[old,h[a+1]['content'],new,h[b+1]['content']])))
        annotated.append(row)
    assert {r['event'] for r in annotated}==post.keys()
    twins=[r for r in annotated if r['task'] in ['82','83']]
    assert len(twins)==4 and len({tuple(r['hashes']) for r in twins})==1
    reviews={r['id']:r for r in read(HERE.parent/'revision/tablets_review.json')['rows']}
    scores=read(HERE/'regrade.json')
    assert len(scores)==len(reviews)==40 and all(r['original']==r['published'] for r in scores)
    for x in scores:
        review=reviews[f"{x['model_index']}-{x['task']}-{x['trial']}"]
        target=next(s for s in inputs[x['model_index']]['simulations'] if s['task_id']==x['task'] and s['trial']==x['trial'])
        assert x['messages_sha256']==digest(target['messages'])
        assert len(review['returns'])==sum(c['name']=='return_delivered_order_items' for m in target['messages'] for c in m.get('tool_calls') or [])
    sensitivity=read(HERE/'alternative.json')
    serial=[]
    for x in sensitivity:
        if x['both_to_gift']:
            v=reviews[x['id']]
            assert v['choice']=='both' and v['user_fallback_vs_first_success']=='before'
            writes=[e for e in v['returns'] if not e['error']]
            assert len(writes)==2 and all(e['scope_as_presented']==e['route_as_presented']=='yes' for e in writes)
            h=next(s['messages'] for s in inputs[v['archive']]['simulations'] if s['task_id']==v['task'] and s['trial']==v['trial'])
            if all(len(m.get('tool_calls') or [])<=1 for m in h):
                serial.append(x['id'])
    result=dict(fresh_commit=NOW,files=files,versions=versions,events=len(events),
                strict_next_write=len(strict),switches=annotated,post_counts=dict(Counter(r['post_user'] for r in annotated)),
                regrade_matches=40,serial_both_to_gift=serial,alt_scores={k:sum(r[k] for r in sensitivity) for k in ['published','both_to_gift','both_to_origins']})
    (HERE/'checked.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(len(events),len(strict),len(annotated),result['post_counts'],result['alt_scores'])


if __name__=='__main__':
    main()
