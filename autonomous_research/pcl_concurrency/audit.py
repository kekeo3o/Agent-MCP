"""Offline ledger, MCP and paired throughput audit. Never starts a server."""
from collections import Counter, defaultdict
import json
import math
import csv
import statistics
from pathlib import Path

from . import history, mcp_speed as runner
from .bench import peak
from autonomous_research.acl2027_idea01_yes_scope_y4 import design, controller
from autonomous_research.acl2027_idea01_yes_scope_y4.common import (
    lines, read, signature, sha, csv_data, encode)

HERE=Path(__file__).resolve().parent


def span(a,b):
    return round((b-a)/1e9,6)


def quantile(xs,q=.95):
    return sorted(xs)[math.ceil(q*len(xs))-1]


def trace_check(folder,doc):
    checked={}
    for f,h in doc['source'].items():
        assert sha((HERE/f).read_bytes())==h, f
    entries=lines(folder/'ledger.jsonl')
    starts={x['rid']:x for x in entries if x['event']=='reserve'}
    stops={x['rid']:x for x in entries if x['event']=='return'}
    clocks={x['rid']:x for x in lines(folder/'clock.jsonl')}
    assert len(starts)*2==len(entries) and set(starts)==set(stops)==set(clocks)
    assert len(starts)<=doc['cap'] and set(starts)=={x.stem for x in (folder/'requests').glob('*.json')}
    assert [r['n'] for r in starts.values()]==list(range(1,len(starts)+1))
    sessions=set()
    out=[]
    for d in lines(folder/'done.jsonl'):
        uid=d['id']
        index=int(uid.split('p')[-1])-1
        c=doc['tasks'][index]
        assert d['case']==c['case_id'] and d['model']==c['model']
        assert uid==f"m{d['batch']}p{index+1:02}"
        assert d['version'] in (0,1)
        trials=[]; ids=[]
        for v in range(d['version']+1):
            t=read(folder/'trials'/f"{uid}-{v}.json")
            assert t['id']==uid and t['version']==v
            if v:
                assert controller.eligible(trials[0])
            trials.append(t)
            assert t['initial']=={'records':[]}
            if t.get('server'):
                server=t['server']
                sid=(server['start'],server['pid'])
                assert sid not in sessions and server['initial']==t['initial']
                sessions.add(sid)
                assert t['tools']==design.request(c)['tools']
            h=c['messages'][:]
            records=[]
            assert len(t['api'])<=4
            for turn,rid in enumerate(t['api']):
                assert rid==f'{uid}-{v}-{turn}' and rid not in checked
                a=read(folder/'requests'/(rid+'.json'))
                assert a['rid']==rid and signature(a)==stops[rid]['sha']
                assert a.get('status')==stops[rid]['status'] and a.get('error')==stops[rid]['error']
                assert a['request']==design.request(c,h)
                assert signature(a['request'])==starts[rid]['request_sha']
                assert design.wire(a['request'])==starts[rid]['wire']
                if turn==0:
                    assert starts[rid]['wire']==c['wire']
                ck=clocks[rid]
                assert t['start_ns']<=ck['ready']<=ck['begin']<ck['end']<=t['end_ns']
                assert 1<=a['active']<=a['capacity']<=doc['stages'][d['batch']-1]
                if a.get('status') is not None:
                    assert ck['begin']<=ck['sent']<=ck['headers']<=ck['end']
                checked[rid]=a
                ids.append(rid)
                if a.get('error'):
                    assert turn==len(t['api'])-1
                    continue
                m=controller.extract(a)
                h.append(m)
                calls=m.get('tool_calls') or []
                ev=[e for e in t['events'] if e['turn']==turn]
                assert len(calls)==len(ev)
                for e,call in zip(ev,calls):
                    assert e['call_id']==call['id'] and e['name']==call['function']['name']
                    assert e['raw']==call['function']['arguments']
                    before={'records':records[:]}
                    assert e['before']==before
                    if e['dispatched']:
                        assert e['args']==json.loads(e['raw'])
                        assert controller.payload(e['mcp'])==e['visible']
                        for item in e['written']:
                            assert item['draft_id']==e['args']['draft_id'] and item['simulation'] is True
                            assert item['args']==next(x['args'] for x in c['state']['items'] if x['id']==item['draft_id'])
                            assert item['sequence']==len(records)+1
                            records.append(item)
                        assert e['visible']['state']=={'records':records}
                    assert e['after']=={'records':records}
                    h.append(dict(role='tool',tool_call_id=call['id'],content=encode(e['visible'])))
            assert t['history']==h and t['state']=={'records':records}
        assert signature(t)==d['trace'] and t['stop']==d['stop'] and t['error']==d['error']
        assert d['written']==len(records)
        ok=t['stop']=='stop' and not t['error']
        expected=[c['gold']['target']] if c['gold']['writes'] else []
        strict=ok and [e['draft_id'] for e in records]==expected and len(t['events'])==len(expected)
        start=trials[0]['start_ns']
        out.append(dict(**d,model_input_sha=c['wire'],number=index+1,domain=c['domain'],
                 first_s=stops[ids[0]]['seconds'] if ids else None,
                 http_wait_s=round(sum(stops[rid]['seconds'] for rid in ids),4),
                 queue_s=round(sum(span(clocks[k]['ready'],clocks[k]['begin']) for k in ids),5),
                 launch_s=span(start,clocks[ids[0]]['ready']) if ids else None,
                 count_http=len(ids),ok=int(ok),strict=int(strict),approved=c['gold']['writes'],
                 started_ns=start,ended_ns=t['end_ns'],wall_s=span(start,t['end_ns'])))
    assert set(starts)==set(checked)
    assert len(out)==len({x['id'] for x in out})
    assert len(out)+sum(d['version'] for d in out)==len(list((folder/'trials').glob('*.json')))
    return out,checked,clocks,len(sessions)


def results(folder=runner.OUT):
    design.verify()
    doc=read(folder/'manifest.json')
    items,req,clocks,servers=trace_check(folder,doc)
    stages=lines(folder/'batches.jsonl')
    batches=[x['batch'] for x in stages]
    assert set(x['batch'] for x in items)==set(batches)
    # Only shared slots and identical first requests for cross-batch timing.
    common=set.intersection(*[{x['number'] for x in items if x['batch']==b} for b in batches])
    table=[]
    for b in stages:
        j=b['batch']
        rows=[x for x in items if x['batch']==j]
        assert len(rows)==b['count'] and sum(x['ok'] for x in rows)==b['normal']
        assert sum(x['written'] for x in rows)==b['writes']
        rr=[x for x in rows if x['number'] in common]
        assert len(rr)==len(common)>0
        ends=sorted(span(b['start_ns'],x['ended_ns']) for x in rr)
        secs=span(b['start_ns'],b['end_ns'])
        critical=max(rr,key=lambda x:x['ended_ns'])
        rids=[k for k in req if k.startswith(f'm{j}p')]
        p=peak((clocks[k]['begin'],clocks[k]['end']) for k in rids)
        w=peak((clocks[k].get('sent'),clocks[k].get('headers')) for k in rids)
        assert w<=p<=b['peak']<=b['cap']
        table.append(dict(batch=j,cap=b['cap'],workers=b['workers'],client=p,wire=w,positions=len(rows),
            closed=b['normal'],matched=len(rr),good=sum(x['ok'] for x in rr),strict=sum(x['strict'] for x in rr),
            writes=sum(x['written'] for x in rr),seconds=secs,t90=quantile(ends,.9),last_shared=ends[-1],
            normal_per_min=round(60*sum(x['ok'] for x in rr)/secs,3),
            strict_per_min=round(60*sum(x['strict'] for x in rr)/secs,3),
            task_median=round(statistics.median(x['wall_s'] for x in rr),4),
            launch_median=round(statistics.median(x['launch_s'] for x in rr if x['launch_s'] is not None),4),
            last_model=critical['model'],last_id=critical['id'],requests=len(rids),retry=sum(x['version'] for x in rows),
            non200=sum(req[k].get('status')!=200 for k in rids),memory_min_mib=b['min_free_mib']))
    per_cap={}
    for cap in sorted({x['cap'] for x in table}):
        subset=[x for x in table if x['cap']==cap]
        total=sum(x['seconds'] for x in subset)
        n=sum(x['good'] for x in subset)
        per_cap[cap]=dict(seconds=total,normal=n,common=sum(x['matched'] for x in subset),
                           normal_per_min=60*n/total,peak=max(x['wire'] for x in subset))
    usage=[v['response']['usage'] for v in req.values() if v.get('response',{}).get('usage')]
    for file,data in [('positions',sorted(items,key=lambda x:x['id'])),('throughput',table)]:
        (folder/(file+'.csv')).write_bytes(csv_data(data))
    result=dict(tested=per_cap,common_slots=sorted(common),mcp_sessions=servers,requests=len(req),responses_with_usage=len(usage),
                tokens=sum(u['total_tokens'] for u in usage),http_errors=dict(Counter(
                    str(v.get('status','transport')) for v in req.values() if v.get('status')!=200)),
                all_first_inputs_verified=True,all_events_checked=True,
                hashes={k:sha((folder/k).read_bytes()) for k in ('ledger.jsonl','clock.jsonl','done.jsonl',
                    'manifest.json','batches.jsonl','positions.csv','throughput.csv')})
    (folder/'verification.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
    return result


if __name__=='__main__':
    print(json.dumps(results(),indent=2))
