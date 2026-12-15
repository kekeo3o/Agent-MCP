"""Read-only progress. No credentials, no inference, safe while a controller is active."""
from collections import Counter
from .common import *

def status():
    z=lines(HERE/'ledger.jsonl')
    data=lines(HERE/'cases.jsonl')
    files={(f.stem.split('-')[0],f.stem.split('-')[1]):f for f in (HERE/'runs').glob('*.json')}
    completed=[read(files.get((c['id'],'1')) or files[(c['id'],'0')]) for c in data if (c['id'],'0') in files]
    res=[x for x in z if x['event']=='reserve']
    ret={x['rid']:x for x in z if x['event']=='return'}
    opened=[(x['rid'],x['model'],x['time']) for x in res if x['rid'] not in ret]
    print(now(),len(completed),'/',len(data),dict(Counter(x['error'] or 'ok' for x in completed)),len(res),'requests')
    print(dict(Counter(c['batch'] for c in data if (c['id'],'0') in files)),opened)
if __name__=='__main__':status()
