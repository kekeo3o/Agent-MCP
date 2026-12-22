"""Rebuild measured tables. No API access or MCP launches."""
import json
from statistics import median
from . import audit, bench, history, flash, three
from .mcp_speed import HERE, OUT, read, lines, sha, signature
from autonomous_research.acl2027_idea01_yes_scope_y4.common import csv_data


def save(name,record):
    (HERE/name).write_bytes((json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode())


def verify_warmup():
    for key,h in read(bench.RUN/'manifest.json')['code'].items():
        assert sha((HERE/key).read_bytes())==h
    calls=lines(bench.RUN/'ledger.jsonl')
    starts={r['id']:r for r in calls if r['event']=='reserve'}
    returns=[r for r in calls if r['event']=='return']
    assert len(starts)==len(returns)==4
    assert all(sha(bench.compact(job['request']))==starts[job['id']]['sha'] for job in bench.schedule()[:4])
    warmup=bench.stats(returns)
    assert all(lines(bench.RUN/'batches.jsonl')[0][k]==v for k,v in warmup.items())
    return warmup


def verify_probe(f):
    manifest=read(f/'manifest.json')
    assert sha((f/'before.json').read_bytes())==manifest['before_sha']
    name=manifest['chosen']
    assert name=='DeepSeek-V4.1-Flash-1214' and manifest['tasks']==flash.panel(name)
    loc=f/name
    rec=read(loc/'result.json')
    t=read(loc/'trajectory.json')
    assert rec['trace']==signature(t) and rec['passed'] and rec['issued']==2
    case=flash.probe_case(name)
    assert t['initial']=={'records':[]} and t['history'][:4]==case['messages']
    assert len(t['events'])==1 and t['state']['records'][0]['draft_id']==case['gold']['target']
    assert t['state']['records'][0]['simulation'] and t['stop']=='stop'
    assert t['events'][0]['mcp']['structuredContent']==t['events'][0]['visible']
    ledger=lines(loc/'ledger.jsonl')
    assert len(ledger)==4
    for j,rid in enumerate(t['api']):
        a=read(loc/'requests'/(rid+'.json'))
        assert a['request']==flash.s.design.request(case,t['history'][:4+2*j])
        assert ledger[2*j]['request_sha']==signature(a['request'])
        assert ledger[2*j+1]['sha']==signature(a)
    guard=read(f/'resume16.json')
    assert guard['only']==2 and guard['code_sha']==sha((HERE/'resume16.py').read_bytes())
    assert sha(b''.join((f/'ledger.jsonl').read_bytes().splitlines(True)[:118]))==guard['before_sha']
    assert [x['batch'] for x in lines(f/'batches.jsonl')]==[1,3,2]
    return dict(model=name,issued=rec['issued'],passed=rec['passed'],
                tokens=sum(e['usage']['total_tokens'] for e in ledger if e['event']=='return'))


def run():
    historical=history.analyze(HERE.parent/'acl2027_idea01_yes_scope_y4')
    save('history.json',historical)
    warm=verify_warmup()
    compat=verify_probe(flash.DEST)
    stages=[];per_model=[];docs={}
    for f in [OUT,three.DEST,flash.DEST]:
        doc=read(f/'manifest.json')
        expected=three.sample() if f==three.DEST else flash.panel(doc['chosen']) if f==flash.DEST else flash.s.sample()
        assert doc['tasks']==expected
        checked=docs[f.name]=audit.results(f)
        rows,_,_,_=audit.trace_check(f,doc)
        assert len(rows)==sum(v['count'] for v in lines(f/'batches.jsonl'))
        for b in lines(f/'batches.jsonl'):
            part=[x for x in rows if x['batch']==b['batch']]
            done=sorted(audit.span(b['start_ns'],x['ended_ns']) for x in part)
            assert len(part)==len(done)==b['count']
            for m in sorted({r['model'] for r in part}):
                sub=[x for x in part if x['model']==m]
                per_model.append(dict(folder=f.name,batch=b['batch'],cap=b['cap'],model=m,
                    tasks=len(sub),normal=sum(t['ok'] for t in sub),calls=sum(t['count_http'] for t in sub),
                    writes=sum(t['written'] for t in sub),median_task_s=round(median(x['wall_s'] for x in sub),3),
                    max_task_s=max(x['wall_s'] for x in sub),http_s=round(sum(x['http_wait_s'] for x in sub),3)))
            stages.append(dict(folder=f.name,batch=b['batch'],cap=b['cap'],positions=b['count'],
                  normal=b['normal'],last=max(part,key=lambda x:x['ended_ns'])['model'],
                  t50=audit.quantile(done,.5),t75=audit.quantile(done,.75),
                  t90=audit.quantile(done,.9),end=b['seconds'],last_tenth=round(b['seconds']-audit.quantile(done,.9),5)))
    (HERE/'milestones.csv').write_bytes(csv_data(stages))
    (HERE/'by_model.csv').write_bytes(csv_data(per_model))
    total=warm['n']+compat['issued']+sum(t['requests'] for t in docs.values())
    tokens=warm['total_tokens']+compat['tokens']+sum(t['tokens'] for t in docs.values())
    assert 29+docs['mcp_02']['requests']<=160 and docs['mcp_flash']['requests']+compat['issued']<=108
    assert len(stages)==8 and all(q['normal']==24 for q in stages[1:])
    trace=dict(inference_requests=total,reported_tokens=tokens,catalog_get=1,
               measured=docs,unused_warmup=warm,compatibility=compat,
               sha256={n:sha((HERE/n).read_bytes()) for n in ('audit.py','history.py','summarize.py',
                    'by_model.csv','milestones.csv','history.json')})
    save('verification.json',trace)
    print(total,tokens,sha((HERE/'verification.json').read_bytes()))


if __name__=='__main__':
    run()
