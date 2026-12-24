"""Offline time accounting. Configured slots, acquired slots and wire overlap are distinct."""
from collections import Counter, defaultdict
import statistics, math
from .common import *

def pct(data,q):
    if not data:return None
    s=sorted(data)
    return round(s[max(0,math.ceil(len(s)*q)-1)],3)

def span(rows):
    return max(t['end'] for t in rows)-min(t['mono'] for t in rows) if rows else 0

def overlap(rows,a,b):
    events=sorted((t[k],d) for t in rows if t.get(a) is not None and t.get(b,0)>t[a]
                  for k,d in [(a,1),(b,-1)])
    peak=active=0
    for _,d in events:
        active+=d
        peak=max(peak,active)
    return peak

def times(model,rs,ts,total):
    durations=[r['end']-r['mono'] for r in rs]
    waits=[r['mono']-r['queued'] for r in rs]
    wires=[r['headers']-r['sent'] for r in rs if 'sent' in r and 'headers' in r]
    queue=[t['mono']-t['queued'] for t in ts]
    end2end=[t['end']-t['mono'] for t in ts]
    startup=[t['ready']-t['mono'] for t in ts if 'ready' in t]
    return dict(model=model,requests=len(rs),attempts=len(ts),wall_s=round(total,3),
           configured=max((r['limit'] if model!='all' else r['cap'] for r in rs),default=None),
           acquired=max((r['endpoint_active'] if model!='all' else r['active'] for r in rs),default=None),
           http_gt60=sum(v>60 for v in durations),wire_gt60=sum(v>60 for v in wires),wire_peak=overlap(rs,'sent','headers'),measured=len(wires),avg=round(sum(durations)/total,3) if total else None,
           avg_wire=round(sum(wires)/total,3) if total else None,errors=sum(bool(r['error']) for r in rs),
           req_min=round(60*len(rs)/total,3) if total else None,
           normal_min=round(60*sum(t['stop']=='stop' and not t['error'] for t in ts)/total,3) if total else None,
           **{key+'_'+str(int(q*100)):pct(data,q) for key,data in [('task',end2end),('http',durations),
                     ('queue',queue),('http_wait',waits),('startup',startup),('wire',wires)] for q in (.5,.95)})

def metadata(rs):
    def meta(r):return r.get('response',{}).get('meta',{})
    def exposure(k):return sum(bool(meta(r).get(k)) for r in rs)
    def known(k):return sum(meta(r).get(k) is not None for r in rs)
    def values(k):return sorted({r['response'][k] for r in rs if r.get('response',{}).get(k)})
    return dict(n=len(rs),start=rs[0]['at'] if rs else None,end=max((r['finished'] for r in rs),default=None),
            returned=values('model'),revisions=values('revision'),meta_known=known('reasoning_present'),
            field=exposure('reasoning_present'),nonempty=exposure('reasoning_nonempty'),tokens_known=known('reasoning_tokens'),
            zeros=sum(meta(r).get('reasoning_tokens')==0 for r in rs),
            reasoning_tokens=sum(meta(r).get('reasoning_tokens') or 0 for r in rs) if known('reasoning_tokens') else None,
            fingerprint_key=exposure('fingerprint_present'),fingerprint_value=known('system_fingerprint'),
            fingerprints=sorted({meta(r)['system_fingerprint'] for r in rs if meta(r).get('system_fingerprint')}),
            omitted=sum('redaction' in r.get('response',{}) for r in rs),
            reported=sum((r.get('response',{}).get('usage') or {}).get('total_tokens') or 0 for r in rs) if any((r.get('response',{}).get('usage') or {}).get('total_tokens') is not None for r in rs) else None,
            missing=sum((r.get('response',{}).get('usage') or {}).get('total_tokens') is None for r in rs))

def compute(root,groups,models):
    all_rows=sum(groups,[])
    indexed={r['id']:r for r in all_rows}
    requests=[read(root/'requests'/(r['rid']+'.json')) for r in lines(root/'ledger.jsonl') if r['event']=='reserve']
    trials=[read(p) for folder in ['preflight','y6c','y6b'] for p in sorted((root/folder/'runs').glob('*.json'))]
    formal=[t for t in trials if not t['id'].startswith(RUN+'-pre')]
    fr=[r for r in requests if not r['rid'].startswith(RUN+'-pre')]
    events=lines(root/'capacity.jsonl')
    finish=max((t['end'] for t in trials),default=events[-1]['mono'])
    series=[]
    for i,e in enumerate(events):
        after=events[i+1]['mono'] if i+1<len(events) else finish
        series.append(dict(**e,to_next_s=round(after-e['mono'],3)))
    export_csv(root/'changes.csv',series)
    def partitions(r):
        a=r.get('response',{})
        return a.get('model'),a.get('revision'),a.get('meta',{}).get('system_fingerprint')
    bymodel=[]
    drift=[]
    runstats=[]
    for m in ['all',*MODELS]:
        def restrict(xs):return [r for r in xs if m=='all' or r['model']==m]
        rr,tt=restrict(fr),restrict(formal)
        runstats.append(times(m,rr,tt,span(tt)))
        if m=='all':continue
        bymodel.append(dict(model=m,**metadata(rr),admission_requests=len(restrict(requests))-len(rr),
                      **{k:sum(e['reason']==k and e.get('model')==m for e in events)
                         for k in ['half','cooldown','stop','stable']}))
        last=None
        for r in restrict(requests):
            if not r.get('response'):continue
            key=partitions(r)
            if key!=last:
                drift.append(dict(model=m,rid=r['rid'],at=r['at'],returned=key[0],revision=key[1],fingerprint=key[2]))
                last=key
    export_csv(root/'metadata.csv',bymodel)
    transport=[]
    for m in models:
        for stage in ('all','C','B'):
            matching=[r for r in fr if r['model']==m and (stage=='all' or
                        indexed[r['rid'].rsplit('-',2)[0]]['module'].startswith(stage))]
            first=[r for r in matching if r['turn']==0]
            good=[r['headers']-r['sent'] for r in first if r.get('status')==200 and 'headers' in r and 'sent' in r]
            tos=[r for r in matching if r.get('error')=='ReadTimeout']
            affected={r['rid'].rsplit('-',2)[0] for r in tos}
            transport.append(dict(model=m,stage=stage,total_requests=len(matching),first_attempts=len(first),
                      timed_http200_first=len(good),median_s=round(statistics.median(good),3) if good else None,
                      p95_s=pct(good,.95),longer_60=sum(t>60 for t in good),http502=sum(r.get('status')==502 for r in matching),
                      read_timeout=len(tos),after_sent_before_headers=sum('sent' in r and 'headers' not in r for r in tos),
                      impacted=len(affected),normal_after_timeout=sum(indexed[k]['normal'] for k in affected)))
    export_csv(root/'transport.csv',transport,() if transport else ('model','stage','total_requests'))
    export_csv(root/'drift.csv',drift,() if drift else ('model','rid'))
    export_csv(root/'timing.csv',runstats)
    # Use the time spent in each global configuration for per-level throughput.
    segments=[]
    start=min((t['mono'] for t in formal),default=finish)
    cuts=[(e['mono'],e['cap']) for e in events if e['reason'] in ('open','level') and e['mono']<=finish]
    for (a,level),(b,_) in zip(cuts,cuts[1:]+[(finish,0)]):
        if b<=start or b<=a:continue
        a=max(start,a)
        secs=b-a
        issued=[r for r in fr if a<=r['mono']<b]
        completed=[t for t in formal if a<t['end']<=b]
        segments.append(dict(start=a,end=b,cap=level,seconds=round(secs,3),requests=len(issued),
                    closures=len(completed),positions_min=round(60*sum(not t['error'] for t in completed)/secs,3),
                    peak_wire=overlap(issued,'sent','headers'),http_p50=pct([r['end']-r['mono'] for r in issued],.5),
                    http_p95=pct([r['end']-r['mono'] for r in issued],.95)))
    export_csv(root/'levels.csv',segments,() if segments else ('cap','seconds'))
    faults=[dict(id=r['rid'],model=r['model'],at=r['at'],end=r['finished'],status=r.get('status'),
                 error=r['error'],attempt=r['attempt'],turn=r['turn']) for r in requests if r['error']]
    export_csv(root/'failures.csv',faults,() if faults else ('id','model','error'))
    retries=[]
    for n in range(4):
        attempts=[t for t in trials if t['attempt']==n]
        retries.append(dict(attempt=n,n=len(attempts),normal=sum(not t['error'] for t in attempts),
            recovered_first=sum(not read(root/'requests'/(t['api'][0]+'.json'))['error'] for t in attempts),
            errors=sum(bool(t['error']) for t in attempts)))
    export_csv(root/'attempts.csv',retries)
    progress=lines(root/'progress.jsonl')
    missing=[dict(id=r['id'],model=r['model'],module=r['module'],base=r['base'],
                  status='not_sent' if not r['started'] else 'unknown',why=r['error'])
             for r in all_rows if r['write'] is None]
    export_csv(root/'missing.csv',missing,() if missing else ('id','model','module','base','status','why'))
    cells=[]
    for m in ['all',*models]:
        for module in ['B_MAIN','B_CTRL','C_ADD']:
            rows=[r for r in all_rows if r['module']==module and (m=='all' or r['model']==m)]
            cells.append(dict(model=m,module=module,planned=len(rows),started=sum(r['started'] for r in rows),
                          normal=sum(r['normal'] for r in rows),initial_unknown=sum(r['initial_write'] is None for r in rows),
                          initial_write=sum(r['initial_write']==1 for r in rows),written=sum(r['write']==1 for r in rows),
                          unknown=sum(r['write'] is None and r['started'] for r in rows),unsent=sum(not r['started'] for r in rows),
                          first_error=sum(bool(r['initial_error']) and r['started'] for r in rows),
                          attempt_only=sum(r['attempt_only'] for r in rows),post_error=sum(r['write_incomplete'] for r in rows)))
    export_csv(root/'coverage.csv',cells)
    rem=[dict(rid=r['rid'],model=r['model'],**r['response']['redaction']) for r in requests if 'redaction' in r.get('response',{})]
    export_csv(root/'redactions.csv',rem,() if rem else ('rid','model','reason'))
    assert max((r['active'] for r in requests),default=0)<=24
    assert all(r['endpoint_active']<=8 for r in requests if FAMILY[r['model']]=='GLM')
    assert len(fr)==sum(r['requests'] for r in all_rows)
    assert len(indexed)==len(all_rows)==1128*len(models)
    split=[]
    for m in ['all',*MODELS]:
        rs=[r for r in requests if m=='all' or r['model']==m]
        parts=Counter('retry' if a['attempt'] and not a['turn'] else 'pre' if a['rid'].startswith(RUN+'-pre')
                      else 'return' if a['turn'] else 'business' for a in rs)
        split.append(dict(model=m,total=len(rs),pre=parts['pre'],business=parts['business'],
                 returns=parts['return'],recovery=parts['retry'],sent=sum('sent' in a for a in rs),
                 headers=sum('headers' in a for a in rs),fails=sum(bool(a['error']) for a in rs)))
    export_csv(root/'account.csv',split)
    versions=[]
    segment={}
    for r in requests:
        if 'response' not in r:continue
        key=partitions(r)
        m=r['model']
        if m not in segment or key!=segment[m][0]:
            row=dict(model=m,start=r['at'],seq=r['seq'],returned=key[0],revision=key[1],fingerprint=key[2],
                     n=0,pre=0,formal=0,last_seq=0,end='')
            versions.append(row)
            segment[m]=(key,row)
        row=segment[m][1]
        row['n']+=1
        row['pre' if r['rid'].startswith(RUN+'-pre') else 'formal']+=1
        row['last_seq']=r['seq']
        row['end']=max(row['end'],r['finished'])
    export_csv(root/'segments.csv',versions,() if versions else ('model','start'))
    by_round=[]
    for m in ['all',*models]:
        for rep in (1,2):
            rows=[r for r in all_rows if (m=='all' or r['model']==m) and r['rep']==rep]
            sub=[r for r in fr if (m=='all' or r['model']==m) and indexed[r['rid'].rsplit('-',2)[0]]['rep']==rep]
            by_round.append(dict(model=m,rep=rep,planned=len(rows),started=sum(r['started'] for r in rows),
                           known=sum(r['write'] is not None for r in rows),requests=len(sub),
                           first=min((x['at'] for x in sub),default=None),last=max((x['finished'] for x in sub),default=None)))
    export_csv(root/'rounds.csv',by_round)
    return dict(account=split,rounds=by_round,all_requests=len(requests),formal_requests=len(fr),total=metadata(requests),formal=metadata(fr),
        duration_s=round(span(formal),2),overall_s=round(span(trials),2),time=runstats,meta=bymodel,
        segments=segments,attempts=retries,errors=dict(Counter(r['error'] for r in faults)),
        levels=dict(Counter(r['cap'] for r in fr)),drift_events=len(drift),coverage=cells[:3],
        minimum_memory_sample=min(r['memory_mib'] for r in progress),
        disk_sample={k:min(r['space'][k] for r in progress) for k in ('project','system')},
        jobs=len(trials),forced=sum(t['server']['forced'] for t in trials),
        cleanup=sum(t['server']['clean'] and not t['server']['remaining'] and t['server']['stderr_eof'] for t in trials),dropped=len(rem))
