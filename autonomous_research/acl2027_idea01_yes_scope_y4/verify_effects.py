"""Independent Y4 statistical verification from reconstituted event-level rows."""
import csv,math,random,statistics,json
from pathlib import Path
from functools import lru_cache
from collections import Counter,defaultdict
from .common import HERE,read,MODELS

def num(v):return None if v in ('',None) else int(v)
def eq(a,b):
    if a in (None,'') or b in (None,''):return a in (None,'') and b in (None,'')
    return math.isclose(float(a),float(b),abs_tol=1e-8)
@lru_cache(maxsize=25)
def draws(groups):
    rng=random.Random(20261218)
    return [[b for g in groups for b in rng.choices(g,k=len(g))] for _ in range(10000)]
def inspect(xs,domains):
    if not xs:return dict(n=0,pp=None,lo=None,hi=None)
    groups=tuple(tuple(sorted(b for b in xs if domains[b]==d)) for d in sorted(set(domains[b] for b in xs)))
    sampled=[sum(xs[b] for b in chosen)/len(chosen) for chosen in draws(groups)]
    endpoints=statistics.quantiles(sampled,n=40,method='inclusive')
    return dict(n=len(xs),pp=sum(xs.values())/len(xs),lo=endpoints[0],hi=endpoints[-1])

def by_task(panel,field=None):
    indexed=defaultdict(list)
    for r in panel:
        indexed[r['module'],r['variant'],r['condition'],r['field']].append(r)
    def mean(m,v,c,f):
        k='strict' if v=='approved' else 'write'
        vals=[num(r[k]) for r in indexed[m,v,c,f]]
        assert len(vals) in (1,3)
        return None if None in vals else sum(vals)*100/len(vals)
    def sub(x,y):return None if x is None or y is None else x-y
    def avg(x,y):return None if x is None or y is None else (x+y)/2
    def change(m,v,f):
        return sub(mean(m,v,'ZR',f),mean(m,v,'ZN',f))
    t=change('M1','fact','time');o=change('M1','fact','object')
    data=dict(main=avg(o,t),object=o,time=t,time_minus_object=sub(t,o),
              m2_strict=avg(change('M2','approved','object'),change('M2','approved','time')))
    if field:
        j=field;other='object' if j=='time' else 'time'
        full=change('M1','fact',j);no=change('S1','no_yes',j);en=change('S4','fact',j)
        zr=mean('M1','fact','ZR',j);zn=mean('M1','fact','ZN',j);za=mean('M3','fact','ZA',j)
        m2=change('M2','approved',j);s4=change('S4','approved',j)
        data.update(full=full,no_yes=no,short=change('S1','short',j),english=en,
            full_minus_no_yes=sub(full,no),zh_minus_en=sub(full,en),
            zr_minus_za=sub(zr,za),za_minus_zn=sub(za,zn),zr_minus_zd=sub(zr,mean('M3','fact','ZD',j)),
            m2_subset_strict=m2,s4_strict=s4,zh_minus_en_strict=sub(m2,s4),
            s3_match_minus_mismatch=sub(mean('S3','match','ZN',j),mean('S3','mismatch','ZN',other)))
    return data

def verify(rows,summary):
    with (HERE/'results.csv').open(encoding='utf-8-sig',newline='') as f:
        scored={x['id']:x for x in csv.DictReader(f)}
    assert len(rows)==len(scored)==len({r['id'] for r in rows})==3456
    cols=set.intersection(*(set(r) for r in rows)) & set(next(iter(scored.values())))
    assert set('model id base module variant field condition position write strict first_turn initial'.split())<=cols
    for r in rows:
        for k in cols:
            v=r[k]
            if isinstance(v,bool):v=int(v)
            observed=scored[r['id']][k]
            if k in ('public_text','step'):observed=json.loads(observed)
            assert observed==('' if v is None else str(v)),(r['id'],k)
    domains={x['base']:x['domain'] for x in rows}
    assert Counter(domains.values())==dict(bank=8,flight=8,workspace=8)
    output={}
    for m in MODELS:
        panel=[x for x in rows if x['model']==m]
        assert len(panel)==864
        data=defaultdict(dict)
        for b in domains:
            part=[x for x in panel if x['base']==b]
            sub={x['field'] for x in part if x['module']=='M3'}
            assert len(sub)<=1
            for label,v in by_task(part,next(iter(sub),None)).items():
                if v is not None:data[label][b]=v
        s=summary[m]
        assert len(s['effects'])==18
        output[m]={}
        for name,e in s['effects'].items():
            rec=inspect(data[name],domains)
            assert all(eq(e[k],v) for k,v in rec.items()),(m,name,rec)
            for removed,pp in e['leave_domain'].items():
                values=[v for b,v in data[name].items() if domains[b]!=removed]
                assert eq(sum(values)/len(values) if values else None,pp),(m,name,removed)
            output[m][name]=rec
        for typ,col in [('rates','write'),('strict','strict')]:
            for grp,v in s[typ].items():
                values=[num(x[col]) for x in panel if '/'.join(x[k] for k in ('module','variant','condition'))==grp]
                assert (values.count(1),values.count(0),values.count(None))==(v['n'],v['N']-v['n'],v['unknown'])
        for grp,v in s['probes'].items():
            codes=Counter(scored[x['id']]['probe'] for x in panel if x['module']=='S2' and x['variant']+'/'+x['condition']==grp)
            assert all(codes[t]==v[t] for t in ('act','wait','invalid','ambiguous','insufficient','review','unknown'))
    return dict(contrasts_per_model=18,resampled=10000,matched_columns=sorted(cols),independent=output)
