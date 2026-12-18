"""Preserve paused indexes and reconcile only verifiably unsent local starts or eligible first failures.
No network. The frozen controller, matrix, request ledger and sent trials never change.
"""
from .common import HERE,lock,read,lines,freeze,sha,signature,now,sys,json,re
from . import replay,design,controller

def safe(root,name):
    p=(root/name).resolve()
    assert p.is_relative_to(root.resolve()) and p==root.resolve()/name
    return p

def plan():
    design.verify()
    _,audit=replay.replay()
    assert not audit['http']['unclosed'] and not audit['isolated'] and not audit['sealed_missing_completion']
    ledger=lines(HERE/'ledger.jsonl')
    seen={r['rid'] for r in ledger if r['event']=='reserve'}
    unsent=[]
    retry=[]
    archived={}
    for r in lines(HERE/'completed.jsonl'):
        uid=r['id']
        assert re.fullmatch('[0-9a-f]{16}',uid)
        token=uid+'-'+str(r['version'])
        if uid in audit['pending_retry_ids']:
            t=read(HERE/'runs'/(token+'.json'))
            assert r['version']==0 and controller.eligible(t)
            assert {k for k in seen if k.startswith(uid+'-')}=={uid+'-0-0'}
            assert not t['state']['records'] and not t['events'] and not t['first_complete']
            retry.append(uid)
        if token not in audit['exception_traces']:continue
        t=read(HERE/'runs'/(token+'.json'))
        if t['api'] or t['events'] or t['state']['records']:continue
        assert t['version']==0 and t['error'] in ('AssertionError','RuntimeError') and t['location'][-1][0]=='gateway.py'
        assert not t['first_complete'] and not t.get('has_response') and not t['initial']['records']
        assert not any(k.startswith(uid+'-') for k in seen) and not list((HERE/'requests').glob(uid+'-*.json'))
        journal=lines(HERE/'journal'/(token+'.jsonl'))
        assert [set(e) for e in journal]==[{'start','state'},{'server','tools'}]
        assert signature(t)==r['trace']
        for name in ('runs/'+token+'.json','journal/'+token+'.jsonl'):
            archived[name]=sha(safe(HERE,name).read_bytes())
        unsent.append(uid)
    assert sorted(retry)==sorted(audit['pending_retry_ids'])
    assert len(set(unsent+retry))==len(unsent)+len(retry)
    if not unsent and not retry:return None
    return dict(unsent=unsent,retry=retry,archived=archived,protected=audit['exception_traces'],
        manifest=audit['manifest_sha256'],ledger=sha((HERE/'ledger.jsonl').read_bytes()),
        ledger_bytes=(HERE/'ledger.jsonl').stat().st_size,completed=sha((HERE/'completed.jsonl').read_bytes()),
        verified=audit['verified'],processes=audit['processes'],checked=now(),script=sha(__import__('pathlib').Path(__file__).read_bytes()))

def filtered(data,record):
    skip=set(record['unsent']+record['retry'])
    kept=[];moved=[]
    for line in data.splitlines(keepends=True):
        uid=json.loads(line)['id']
        if uid in skip:moved.append(uid)
        else:kept.append(line)
    assert sorted(moved)==sorted(skip)
    return b''.join(kept)

def check():
    out=[]
    for root in sorted((HERE/'pauses').glob('pause-*')):
        d=read(root/'recovery.json')
        old=(root/'completed.jsonl').read_bytes()
        assert sha(old)==d['completed'] and sha((HERE/'manifest.json').read_bytes())==d['manifest']
        ledger=(HERE/'ledger.jsonl').read_bytes()[:d['ledger_bytes']]
        assert sha(ledger)==d['ledger']
        sent={json.loads(line)['rid'].split('-')[0] for line in ledger.splitlines()}
        assert not (sent & set(d['unsent'])) and set(d['retry'])<=sent
        assert (HERE/'completed.jsonl').read_bytes().startswith(filtered(old,d))
        for name,h in d['archived'].items():
            assert sha(safe(root,name).read_bytes())==h
        for uid in d['unsent']:
            t=read(root/'runs'/(uid+'-0.json'))
            assert t['api']==t['events']==t['state']['records']==[]
        for uid in d['retry']:assert controller.eligible(read(HERE/'runs'/(uid+'-0.json')))
        out.append(dict(path=root.relative_to(HERE).as_posix(),unsent=len(d['unsent']),retry=len(d['retry']),
                        sha=sha((root/'recovery.json').read_bytes())))
    return out

def apply(d):
    assert d
    folder=safe(HERE,'pauses/pause-'+str(d['ledger_bytes']))
    folder.mkdir(parents=True,exist_ok=False)
    freeze(folder/'recovery.json',d)
    index=HERE/'completed.jsonl'
    old=index.read_bytes()
    assert sha(old)==d['completed'] and sha((HERE/'ledger.jsonl').read_bytes())==d['ledger']
    kept=filtered(old,d)
    # Preserve the exact old index and each local start before rebuilding the active index.
    for name,h in d['archived'].items():
        src=safe(HERE,name)
        dest=safe(folder,name)
        assert sha(src.read_bytes())==h and not dest.exists()
        dest.parent.mkdir(parents=True,exist_ok=True)
        src.rename(dest)
    index.rename(folder/'completed.jsonl')
    freeze(index,kept)
    print(check())
    _,after=replay.replay()
    assert sorted(d['retry'])==sorted(after['pending_retry_ids']) and not after['isolated']

if __name__=='__main__':
    with lock():
        if sys.argv[1:]==['--check']:print(check())
        else:
            d=plan()
            print('unsent and retry', (len(d['unsent']),len(d['retry'])) if d else 'none')
            if d and sys.argv[1:]==['--apply']:apply(d)
