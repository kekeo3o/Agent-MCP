"""Read only operational counters. May be called while the controller runs."""
from .common import *
from collections import Counter
def tail(path):
    if path.exists():
        with path.open('rb') as f:
            f.seek(max(0,path.stat().st_size-8192))
            for s in reversed(f.read().splitlines()):
                try:return json.loads(s)
                except ValueError:continue
def records(path):
    if not path.exists():return
    with path.open('rb') as stream:
        for row in stream:
            if row.endswith(b'\n'):yield json.loads(row)

def status():
    ids={};kinds=Counter();errors=Counter();usage=0;reported=0;received=0
    for e in records(HERE/'ledger.jsonl'):
        if e['event']=='reserve':
            ids[e['rid']]=e['model'];kinds[e['kind']]+=1
        else:
            received+=1
            if e.get('error'):errors[ids[e['rid']],e['error']]+=1
            if e.get('usage'):
                usage+=e['usage'].get('total_tokens',0)
                reported+=1
    completed=list(records(HERE/'completed.jsonl'))
    return dict(checked=now(),space=space(),last=tail(HERE/'progress.jsonl'),http=len(ids),in_flight=len(ids)-received,
            request_counts=kinds,errors={str(k):v for k,v in errors.items()},tokens=usage,reported=reported,
            finished=len(completed),remaining=3456-len(completed),
            by_model=Counter(r['model'] for r in completed),last_done=completed[-1]['time'] if completed else None)
if __name__=='__main__':print(encode(status()))
