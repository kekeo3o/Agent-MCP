"""Read-only local progress summary and eligibility checks. No gateway construction."""
from .controller import *
from types import SimpleNamespace
from collections import Counter

def inspect_run():
    verify_data=read(HERE/'manifest.json')
    g=SimpleNamespace(ledger=Ledger(HERE/'ledger.jsonl'))
    reserved=g.ledger.ids
    returned={x['rid'] for x in lines(HERE/'ledger.jsonl') if x['event']=='return'}
    print(now(),len(reserved),'total reserved',g.ledger.pre,'preflight',len(reserved-returned),'pending')
    for filename in ('controls.jsonl','cases.jsonl'):
        cases=lines(HERE/filename)
        status=Counter(existing(c,g) for c in cases)
        print(filename,len(cases),dict(status))
        if filename=='cases.jsonl':assert len(cases)==verify_data['formal']
        ended=[]
        for c in cases:
            versions=[tracepath(c['id'],i) for i in (1,0) if tracepath(c['id'],i).exists()]
            if versions:ended.append(read(versions[0]))
        print('endings',dict(Counter(x['error'] or x['stop'] for x in ended)))
if __name__=='__main__':inspect_run()
