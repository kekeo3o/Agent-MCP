"""Offline evidence audit. Does not edit or dispatch any trajectory."""
from .report import *
from .gate import check
from importlib.metadata import version

def check_export():
    assert version('mcp')=='1.30.0'
    check()
    records=list(read())
    frozen=all_cases()
    assert len({c['uid'] for c in frozen})==len(frozen)
    data=[json.loads(line) for line in (HERE/'traces.jsonl').read_bytes().splitlines()]
    assert len(data)==len(records)
    requests={}
    def inspect(k):
        if isinstance(k,list):
            for x in k:inspect(x)
        if isinstance(k,dict):
            assert not set(k)&{'reasoning','reasoning_content','thinking','reasoning_details','authorization','prompt_token_ids'}
            for x in k.values():inspect(x)
    for (c,t),x in zip(records,data):
        assert x==t
        inspect(t['api'])
        h=copy.deepcopy(c['messages'])
        if 'writer' in c and t.get('summary'):
            h[-1]['content']=h[-1]['content'].replace('{summary}',t['summary'])
        for i,a in enumerate(t['api']):
            assert a['id']==c['uid']+'-'+str(i)
            assert a['id'] not in requests
            requests[a['id']]=a
            q=a['request']
            assert q['model']==(MODEL2 if c['phase']=='second' else CONFIG['model'])
            assert all(q[k]==v for k,v in CONFIG.items() if k!='model')
            if i==0 and 'writer' in c:
                assert 'tools' not in q and q['messages']==c['writer']
                continue
            assert q['messages']==h and q['tools']==[dict(type='function',function=j) for j in c['tools']]
            if a.get('error'):continue
            msg=assistant(a)
            h.append(msg)
            turn=i-int('writer' in c)
            calls=msg.get('tool_calls') or []
            events=[e for e in t['events'] if e['turn']==turn]
            assert len(calls)==len(events)
            for call,event in zip(calls,events):
                assert call['function']['name']==event['name']
                if event["dispatched"]:
                    assert json.loads(call['function']['arguments'])==event['args']
                    assert payload(event['mcp'])==dict(visible=event['result'],snapshot=event['after'])
                h.append(dict(role='tool',content=dumps(event['result']),tool_call_id=call['id']))
        assert h==t['history']
        journal=[json.loads(y) for y in (RUN/'journal'/(t['uid']+'.jsonl')).read_bytes().splitlines()]
        assert [y["api"] for y in journal if 'api' in y]==t["api"]
        assert [y["event"] for y in journal if 'event' in y]==t["events"]
    u=usage(records)
    ledger=[json.loads(s) for s in (RUN/'ledger.jsonl').read_bytes().splitlines()]
    assert all(i==v["n"] for i,v in enumerate((r for r in ledger if r['event']=='reserve'),1))
    ids=[v["id"] for v in ledger if v["event"]=="reserve"]
    assert set(ids[17:])==set(requests)
    running=set()
    maximum=0
    for e in ledger:
        if e['id']=='v2-pre-act-0' and e['event']=='reserve':
            assert running=={'3523b8ec47229a-0','c560c68bc22063-1'}
            running.clear() # v1 process terminated, two unreturned reservations retained.
        if e['event']=='reserve':
            running.add(e['id'])
            maximum=max(maximum,len(running))
        else:running.remove(e['id'])
    assert maximum<=2
    print("API reservations",u["requests"],"max client concurrency",maximum,"response gaps",u['missing_returns'])
    print("traces",len(records),"planned",len(frozen),"MCP dispatched",sum(e["dispatched"] for c,t in records for e in t['events']))
    print(Counter((c['phase'],t['stop']) for c,t in records))
    summary=dict(frozen=len(frozen),verified=len(records),missing=[c['uid'] for c in frozen if not result_path(c).exists()],
        max_inflight=maximum,requests=u['requests'],mcp_dispatch=sum(e['dispatched'] for _,t in records for e in t['events']),
        hash={p.name:digest(p.read_bytes()) for p in [HERE/'traces.jsonl',HERE/'results.csv',RUN/'ledger.jsonl',*FROZEN.glob('*.json*')]})
    (HERE/'verification.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
if __name__=='__main__':check_export()
