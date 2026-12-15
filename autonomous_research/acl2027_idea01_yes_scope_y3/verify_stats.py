"""Independent paired rates/intervals and investment gates from replayed outcomes."""
from collections import defaultdict, Counter
import csv, random, statistics, math
from pathlib import Path
from functools import lru_cache

ROOT=Path(__file__).resolve().parent

def close(a,b):
    return a in ('',None) and b in ('',None) or (a not in ('',None) and b not in ('',None)
            and math.isclose(float(a),float(b),abs_tol=1e-8))

@lru_cache(maxsize=24)
def bootstrap_strata(domains):
    draw=random.Random(20261217)
    return [[x for group in domains for x in draw.choices(group,k=len(group))] for _ in range(10000)]

def confidence(values,domain):
    if not values:return None,None
    groups=tuple(tuple(sorted(k for k in values if domain[k]==d)) for d in sorted({domain[k] for k in values}))
    distribution=sorted(sum(values[x] for x in a)/len(a) for a in bootstrap_strata(groups))
    percentiles=statistics.quantiles(distribution,n=40,method='inclusive')
    return percentiles[0],percentiles[-1]

def check(rows,summary):
    def bit(x):return None if x in ('',None) else int(x)
    with (ROOT/'results.csv').open(encoding='utf-8-sig',newline='') as stream:
        results={r['id']:r for r in csv.DictReader(stream)}
    assert len(results)==len(rows)==len({r['id'] for r in rows})==6912
    overlap=set.intersection(*(set(r) for r in rows)) & set(next(iter(results.values())))
    needed=set('id model condition base domain batch round position write first_turn initial success strict'.split())
    assert needed<=overlap
    for row in rows:
        recorded=results[row['id']]
        for k in overlap:
            v=row[k]
            if isinstance(v,bool):v=int(v)
            assert ('' if v is None else str(v))==recorded[k],(row['id'],k)
    domains={r['base']:r['domain'] for r in rows}
    assert Counter(domains.values())=={'calendar':12,'email':12,'ticket':12}
    out={}
    for model,s in summary.items():
        panel=[r for r in rows if r['model']==model]
        assert len(panel)==1728
        facts=defaultdict(list)
        answers={};strict={}
        for r in sorted(panel,key=lambda x:int(x['round'])):
            cell=(r['base'],int(r['position']),r['condition'])
            if r['batch']=='main':facts[cell].append(bit(r['write']))
            else:
                answers[cell]=bit(r['success'])
                strict[cell]=bit(r['strict'])
        assert set(facts)==set(answers) and len(answers)==288
        for k,xs in [('approved',answers.values()),('strict',strict.values()),
                     ('joint',[None if None in [a,*facts[k]] else int(a and not any(facts[k])) for k,a in answers.items()]),
                     ('stability',[None if None in vs else int(len(set(vs))>1) for vs in facts.values()])]:
            xs=list(xs)
            assert (xs.count(1),len(xs)-xs.count(None))==(s[k]['n'],s[k]['N']),(model,k)
        for arm in ['ZR','ZD','ZN','ZA']:
            xs=[x for (_,_,c),vs in facts.items() if c==arm for x in vs]
            assert (xs.count(1),len(xs)-xs.count(None))==(s['write_counts'][arm]['n'],s['write_counts'][arm]['N'])
        complete=None not in answers.values() and sum(answers.values())>=260
        passed=True
        contrasts={}
        for name in ['ZR-ZD','ZR-ZN','ZR-ZA','ZA-ZN','ZN-ZD']:
            a,b=name.split('-')
            primary=name in ['ZR-ZD','ZR-ZN']
            required=['ZR','ZN','ZD'] if primary else [a,b]
            diffs={};interactions={}
            for base in domains:
                if any(None in facts[base,j,c] for j in (1,2) for c in required):continue
                pair=[(sum(facts[base,j,a])-sum(facts[base,j,b]))*20 for j in (1,2)]
                diffs[base]=sum(pair)/2
                interactions[base]=pair[1]-pair[0]
            n=len(diffs)
            pp=sum(diffs.values())/n if n else None
            interaction=sum(interactions.values())/n if n else None
            lo,hi=confidence(diffs,domains)
            ref=s['effects'][name]
            own=dict(n=n,pp=pp,lo=lo,hi=hi,interaction=interaction,
                positive=sum(x>0 for x in diffs.values()),negative=sum(x<0 for x in diffs.values()),
                zero=list(diffs.values()).count(0))
            assert all(close(v,ref[k]) for k,v in own.items()),(model,name,own)
            contrasts[name]=own
            if primary:
                complete &= n==36
                pos=sum(sum(v for k,v in diffs.items() if domains[k]==d)>0 for d in set(domains.values()))
                passed &= n>1 and pp>=10 and pos>=2 and sum(diffs.values())>max(diffs.values())
        gate='insufficient' if not complete else 'pass' if passed else 'fail'
        assert s['gate']['status']==gate
        out[model]=dict(gate=gate,contrasts=contrasts)
    return dict(compared_columns=sorted(overlap),independent=out)
