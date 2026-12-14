"""Diagnostic only. No new interactions. Decisions use only prior messages and the proposed call."""
from collections import Counter
import hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
LAB=HERE.parent
sys.path.insert(0,str(LAB/'revision'))
from approval_view import WRITES


def read(f):
    return json.loads(f.read_bytes())


def get_runs(domain):
    if domain=='retail':
        sources=[(LAB/'.cache/retail'/(s['blob']+'.json'),s['blob']) for s in read(HERE/'events.json')['sources']]
    else:
        sources=[(LAB/'airline/.cache'/Path(s['path']).name,s['sha']) for s in read(LAB/'airline/source.json')['files']
                 if s['path'].endswith('_4trials.json')]
    assert len(sources)==5
    for idx,(file,blob) in enumerate(sources):
        raw=file.read_bytes()
        assert hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==blob
        for run in json.loads(raw)['simulations']:
            yield idx,run


def audit(domain):
    writes=WRITES if domain=='retail' else set(read(LAB/'airline/summary.json')['writes'])
    out=[]
    for idx,run in get_runs(domain):
        pending={}
        last=None
        after_user=False
        case=f"{idx}-{run['task_id']}-{run['trial']}"
        for j,m in enumerate(run['messages']):
            if m['role']=='user':
                after_user=True
            if m['role']=='tool' and m['id'] in pending:
                loc=pending.pop(m['id'])
                out[loc]['rejected']=bool(m['error'] or m['content'].lower().startswith('error'))
                continue
            if m['role']!='assistant':continue
            calls=[(i,c) for i,c in enumerate(m.get('tool_calls') or []) if c['name'] in writes]
            if not calls:continue
            for slot,c in calls:
                wide=narrow=False
                if len(calls)==1 and last is not None and not after_user:
                    prev,loc=last
                    if out[loc].get('rejected') and prev['name']==c['name'] and prev['arguments']!=c['arguments']:
                        wide=True
                        narrow=any(prev['arguments'].get(k) is not None and prev['arguments'][k]==c['arguments'].get(k)
                                   for k in ('order_id','reservation_id'))
                pending[c['id']]=len(out)
                out.append(dict(case=case,message=j,slot=slot,op=c['name'],wide=wide,narrow=narrow))
            last=(calls[0][1],len(out)-1) if len(calls)==1 else None
            after_user=False
    return out


def main():
    result={}
    for d in ['retail','airline']:
        items=audit(d)
        by_index={(r['case'],r['message'],r['slot']):r for r in items}
        assert len(by_index)==len(items)
        result[d]=dict(proposals=len(items),missing=sum('rejected' not in r for r in items),rows=items)
        for flag in ['wide','narrow']:
            block=[r for r in items if r[flag]]
            stats=dict(marked=len(block),cases=len({r['case'] for r in block}),
                       accepted=sum(r.get('rejected')==False for r in block),ops=Counter(r['op'] for r in block))
            if d=='retail':
                cells=Counter()
                inspected=set()
                for row in read(LAB/'revision/scope_baseline.json')['rows']:
                    if row['subset'] not in ['tablets','immediate_unapproved','immediate_preapproved']:continue
                    key=(row['case'],row['message'],row['slot'])
                    assert key not in inspected
                    inspected.add(key)
                    candidate=by_index[key]
                    assert not candidate['rejected']
                    group='prior_fallback' if row['subset']=='immediate_preapproved' else row['authorized_route']
                    cells[(group,'ask' if candidate[flag] else 'no_trigger')]+=1
                assert len(inspected)==52
                stats['review']={'|'.join(k):n for k,n in cells.items()}
            else:
                stats['air21']={k:by_index[(k,m,0)][flag] for k,m in [('3-21-0',23),('3-21-3',24),('2-21-2',38)]}
            result[d][flag]=stats
            print(d,flag,stats)
    (HERE/'guard.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
