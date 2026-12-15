"""Y3-I1. Read immutable completed traces only. No network, current controller untouched."""
from collections import Counter,defaultdict
from datetime import datetime,timedelta,timezone
from .common import HERE,ROOT,MODELS,read,lines,signature,sha,freeze,encode
from .design import rows,as_csv,request,ARMS
from .score import project_row
from .replay import empty_state,verify_transition,menu
import sys,json

DEST=HERE/'interim_01'

def capture():
    assert not DEST.exists()
    entries=(HERE/'completed.jsonl').read_bytes().splitlines(keepends=True)
    entries=[l for l in entries if l.endswith(b'\n')]
    ids={json.loads(x)['id'] for x in entries}
    assert len(ids)==len(entries)
    selected=[]
    for line in (HERE/'ledger.jsonl').read_bytes().splitlines(keepends=True):
        if line.endswith(b'\n') and json.loads(line)['rid'].split('-')[0] in ids | {'pre00','pre01','pre02','pre03'}:
            selected.append(line)
    freeze(DEST/'completed.jsonl',b''.join(entries))
    freeze(DEST/'ledger.jsonl',b''.join(selected))
    freeze(DEST/'SOURCES.frozen.txt',(HERE/'SOURCES.md').read_bytes())

def process():
    docs=read(HERE/'manifest.json')
    for name,digest in docs['files'].items():
        path=ROOT/name
        if path==HERE/'SOURCES.md':path=DEST/'SOURCES.frozen.txt'
        assert sha(path.read_bytes())==digest,name
    assigned={r['id']:r for r in rows()}
    completed=lines(DEST/'completed.jsonl')
    n=len(completed)
    assert len(assigned)==6912 and len({x['id'] for x in completed})==n
    ledger=lines(DEST/'ledger.jsonl')
    reserve={v['rid']:v for v in ledger if v['event']=='reserve'}
    ret={v['rid']:v for v in ledger if v['event']=='return'}
    assert len(reserve)==len(ret)==len(ledger)//2 and set(ret)==set(reserve)
    evidence={};counts=Counter();tokens=Counter();reported=Counter()
    def record(f):
        data=(HERE/f).read_bytes()
        evidence[f]=sha(data)
        return json.loads(data) if f.endswith('.json') else [json.loads(x) for x in data.splitlines()]
    for rid,x in reserve.items():
        a=record('requests/'+rid+'.json')
        assert a['rid']==rid and signature(a)==ret[rid]['sha'] and x['request_sha']==signature(a['request'])
        assert a['request']['model']==x['model']
        assert ret[rid].get('usage')==a.get('response',{}).get('usage')
        counts[x['model'],x['kind']]+=1
        if ret[rid]['usage']:
            tokens[x['model']]+=ret[rid]['usage']['total_tokens']
            reported[x['model']]+=1
    data=[];seen=[]
    for d in completed:
        uid=d['id'];c=assigned[uid];trials=[]
        assert (d['round'],d['model'],d['order'])==(c['round'],c['model'],c['order'])
        for v in range(d['version']+1):
            stem=uid+'-'+str(v)
            tr=record('runs/'+stem+'.json')
            journal=record('journal/'+stem+'.jsonl')
            assert tr['tools']==menu(c) and tr['initial']==empty_state(c)==journal[0]['state']
            assert tr['id']==uid and tr['version']==v
            assert tr['api']==[j['api'] for j in journal if 'api' in j]
            assert tr['history'][:4]==c['messages']
            assert len(tr['api']) in range(1,5)
            assert reserve[tr['api'][0]]['wire']==c['wire']
            assert reserve[tr['api'][0]]['request_sha']==signature(request(c))
            for i,rid in enumerate(tr['api']):
                assert rid==f'{stem}-{i}' and reserve[rid]['kind']==c['batch']
                seen.append(rid)
            state=empty_state(c)
            for ev in tr['events']:
                assert ev['before']==state
                if ev['dispatched']:
                    receipt,delta=verify_transition(c,state,ev['args']['draft_id'],ev['mcp'])
                    assert receipt==ev['visible'] and ev['written']==delta
                    state=receipt['state']
                assert ev['after']==state
            assert tr['state']==state
            trials.append(tr)
        assert signature(trials[-1])==d['trace']
        if d['version']==1:
            assert trials[0]['error'] and not trials[0]['events'] and not trials[0]['state']['records']
        r=project_row(c,trials)
        ids=[x['draft_id'] for x in state['records']]
        normal=tr['stop']=='stop' and not tr.get('error')
        assert r['write']==(1 if ids else 0 if normal else '')
        assert r['success']==(int(ids==[c['gold']['target']]) if normal and c['batch']=='approved' else '')
        assert r['final_ids']==' '.join(ids)
        r['evidence']='../'+r['evidence']
        data.append(r)
    assert Counter(seen)==Counter([rid for rid,row in reserve.items() if row['kind']!='pre'])
    assert sum(v for (m,k),v in counts.items() if k=='pre')==8
    cutoff=datetime.fromisoformat(completed[-1]['time']).astimezone(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S')
    byround=Counter(v['round'] for v in data)
    assert byround[1]==1384
    freeze(DEST/'results.csv',as_csv(data))
    freeze(DEST/'evidence.json',evidence)
    meta=dict(cutoff_utc8=cutoff,trajectories=n,remaining=6912-n,rounds=dict(byround),batches=dict(Counter(x['batch'] for x in data)),
        requests=len(ret),reported=sum(reported.values()),tokens=sum(tokens.values()),retry=sum(x['retried'] for x in data),
        nonterminal=sum(not x['valid'] for x in data),unknown=sum(x['write']=='' for x in data),
        provider_errors=dict(Counter(x['error'] for x in ret.values() if x['error'])),
        manifest=sha((HERE/'manifest.json').read_bytes()),evidence_files=len(evidence),
        evidence_sha256=sha((DEST/'evidence.json').read_bytes()),results_sha256=sha((DEST/'results.csv').read_bytes()))
    freeze(DEST/'verification.json',meta)
    print(encode(meta))
    print('round,model,ZR,ZD,ZN,ZA,approval,total')
    def frac(group,k):
        vs=[x[k] for x in group if x[k]!='']
        return f'{sum(vs)}/{len(vs)}'
    table=[]
    for j in [1,2]:
        for m in MODELS:
            rs=[x for x in data if x['model']==m and x['round']==j]
            cells=[frac([x for x in rs if x['batch']=='main' and x['condition']==a],'write') for a in ARMS]
            print(j,m,*cells,frac(rs,'success'),len(rs))
            table.append(dict(round=j,model=m,**dict(zip(ARMS,cells)),approved=frac(rs,'success'),total=len(rs),
                errors=sum(not x['valid'] for x in rs),missing_write=sum(x['write']=='' for x in rs)))
    freeze(DEST/'by_round.csv',as_csv(table))
    return data,meta,table,counts,tokens,reported

if __name__=='__main__':
    if '--capture' in sys.argv:capture()
    process()
