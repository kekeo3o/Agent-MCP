"""Read only aggregate timing counters and ledger from Y4. No requests."""
from collections import defaultdict
from pathlib import Path
from datetime import datetime
import statistics, json, math, hashlib, csv


def lines(path):
    return [json.loads(x) for x in path.read_bytes().splitlines()]


def analyze(root):
    ledger = root/'ledger.jsonl'
    records = lines(ledger)
    calls = {t['rid']:t for t in records if t['event']=='reserve'}
    done = {t['rid']:t for t in records if t['event']=='return'}
    assert len(calls)==len(done)==4553 and calls.keys()==done.keys()
    def dt(time):
        return datetime.fromisoformat(time).timestamp()
    def first(key):
        return calls[key]['kind'] not in ('pre','S2') and key.endswith('-0-0')
    by_model = {}
    total = sum(t['seconds'] for k,t in done.items() if first(k))
    for name in sorted({d['model'] for d in calls.values()}):
        series=defaultdict(list)
        for key,t in calls.items():
            if t['model']==name and first(key):
                series[t['wire']].append(done[key]['seconds'])
        xs = sorted(x for group in series.values() for x in group)
        assert len(xs)==744
        slow=[v for v in xs if v>60]
        triplets=[g for g in series.values() if len(g)==3]
        by_model[name]=dict(first=len(xs),p50=statistics.median(xs),p95=xs[math.ceil(.95*len(xs))-1],
            slow=len(slow),slow_share_all_seconds=sum(slow)/total,triplets=len(triplets),
            crossed_60=sum(min(g)<=60<max(g) for g in triplets))
    with (root/'concurrency.csv').open(encoding='utf-8-sig') as f:
        changes=[(dt(x['time']),int(x['cap'])) for x in csv.DictReader(f)]
    controllers = lines(root/'commands.jsonl')[:2]
    progress=lines(root/'progress.jsonl')
    completed=lines(root/'completed.jsonl')
    windows=defaultdict(float)
    counts=defaultdict(int)
    for run in controllers:
        start=dt(run['start'])
        end=max(dt(r['at']) for r in progress if r['pid']==run['pid'])
        ticks=[(start,4),*((t,n) for t,n in changes if start<t<end),(end,0)]
        for (t,c),(u,_) in zip(ticks,ticks[1:]):
            windows[c]+=u-t
            counts[c]+=sum(t<=dt(q['time'])<u for q in completed)
    assert sum(counts.values())==3456
    return dict(ledger_sha256=hashlib.sha256(ledger.read_bytes()).hexdigest(),tool_first=by_model,
                time_at_ceiling={k:dict(seconds=round(v,3),closed=counts[k]) for k,v in sorted(windows.items())})


if __name__=='__main__':
    data=analyze(Path(__file__).resolve().parent.parent/'acl2027_idea01_yes_scope_y4')
    print(json.dumps(data,indent=2))
