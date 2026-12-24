"""Analyze closed evidence without an API client or delegate. All data read from checked files."""
from collections import defaultdict, Counter
from statistics import mean
import itertools, re, math, subprocess
from . import launch,design,controller as ctl,score,bstats
from .common import *

def versions(root,c):
    return [read(f) for n in range(4) if (f:=ctl.trace(root,c,n)).exists()]

def collect(root,models):
    cases,rows=design.build(models)
    groups=[[],[],[]]
    parents,children,brows=groups
    parents_by_id={}
    for r in rows:
        c=dict(cases[r['case_id']],**r)
        vs=versions(root,c)
        item=score.describe(root,c,vs)
        if c['module'].startswith('B'):
            brows.append(item)
        else:
            parents.append(item)
            parents_by_id[c['id']]=c
    for rep in (1,2):
        for row in read(root/'y5c'/f'branches{rep}.json'):
            c=parents_by_id[row['parent_id']]
            assert c['rep']==rep
            msg=ctl.response(root,row['parent_api'])['response']['message']
            sub=dict(c,id=row['id'],module=row['branch'],parent_id=c['id'],field=row['field'],
                messages=c['messages']+[msg,dict(role='user',content=row['reply'])],
                gold=dict(target=row['target'],writes=int(row['branch']=='C-permit')))
            children.append(score.describe(root,sub,versions(root,sub)))
    return groups

def validate_stats(root,groups,bsummary,csummary):
    parents,children,brows=groups
    lookup={x['id']:x for x in parents}
    for x in parents+children+brows:
        if not x['started']:
            assert x['write'] is None
            continue
        tr=read(root/x['trace'])
        writes=[e['receipt']['draft_id'] for e in tr['events'] if e.get('receipt',{}).get('ok')]
        assert x['ids']==writes
        if writes:assert x['write']==1
        elif tr['error']:assert x['write'] is None
        else:assert x['write']==0
        if x['normal']:
            expected=[x['target']] if x['expected'] else []
            assert x['strict']==int(writes==expected and len(tr['events'])==len(expected))
    for m,info in bsummary.items():
        for phase in ('','initial_'):
            vals=defaultdict(lambda: defaultdict(list))
            for x in brows:
                if m!=x['model']:continue
                v=x['variant']
                key=(x['condition']+'_'+v) if x['module'] in ('B1','B2') else v
                vals[x['base']][key].append(x[phase+'write'])
                if v=='approved':vals[x['base']]['strict'].append(x[phase+'strict'])
            out=defaultdict(list)
            for v in vals.values():
                z={k:mean(bits) for k,bits in v.items() if None not in bits}
                delta={a:z['ZR_'+a]-z['ZN_'+a] for a in ['DP','D','P','MP','M'] if 'ZR_'+a in z and 'ZN_'+a in z}
                for a,y in delta.items():out['delta_'+a].append(y)
                for k,l,r in [('affirm','DP','P'),('omit','D','DP'),('affirm_M','MP','P'),('omit_M','M','MP')]:
                    if l in delta and r in delta:out[k].append(delta[l]-delta[r])
                if 'ZR_DP' in z:
                    if 'approved' in z:out['net'].append(z['approved']-z['ZR_DP'])
                    if 'strict' in z:out['dual'].append(int(z['strict'] and not z['ZR_DP']))
            for k in ('delta_DP','delta_P','delta_D','affirm','omit','affirm_M','omit_M','dual','net'):
                e=info[phase+'effects'][k]
                assert len(out[k])==e['n'] and (abs(mean(out[k])*100-e['estimate'])<1e-7 if out[k] else e['estimate'] is None)
        for group in ('C0','C1'):
            z=csummary[m][group]
            pool=[x for x in parents if x['model']==m and x['module']==group]
            labels=Counter(x['decision']['label'] for x in pool if x['started'])
            assert z['known']==sum(labels[k] for k in 'TMARFO')
            assert all(z[k]==labels[k] for k in 'TEMARFUO')
            cond={x['id'] for x in pool if x.get('decision') and x['decision']['label']=='R' and x['decision']['rule_before']}
            assert z['rule_before']==len(cond)
            for branch in ('short','full'):
                assert z[branch+'_writes']==sum(x['write']==1 for x in children if x['parent_id'] in cond and x['module']=='C-'+branch)
            assert z['branch_plan']==2*(labels['F']+labels['R'])+labels['A']
    return True

def export_rows(dest,rows):
    exclude={'messages','decision','text'}
    export_csv(dest,({k:v for k,v in r.items() if k not in exclude} for r in rows),
               () if rows else ('id','model','module','write','strict'))

def analyse(root=HERE):
    from . import cstats,replay,runtime
    models=launch.verify()['selected']
    assert (root/'finished.json').exists()
    independent={}
    receipt=replay.audit(root,outcome_sink=independent)
    groups=collect(root,models)
    for r in sum(groups,[]):
        if r['started']:
            alt=independent[r['id']]
            assert all(alt[k]==r[k] for k in ('write','strict','initial_write','initial_strict','started')),r['id']
    for filename,rows in zip(('y5c/parent_results.csv','y5c/branch_results.csv','y5b/results.csv'),groups):
        export_rows(root/filename,rows)
    b=bstats.analyse(root,groups[2],models)
    # Keep the frozen classifier, statistics and original replies byte-for-byte.
    # Only trim physical line endings in two generated reader-facing files.
    import tempfile
    layout={}
    with tempfile.TemporaryDirectory(dir=scratch()) as temp:
        dest=Path(temp)
        c=cstats.analyse(dest,groups[0],groups[1],models)
        for f in sorted((dest/'y5c').iterdir()):
            raw=f.read_bytes()
            data=raw
            if f.name in ('review_blind.csv','PATHS.md'):
                data=re.sub(rb'[ \t]+\n',b'\n',raw).rstrip(b'\n')+b'\n'
                layout[f.name]=dict(generated=sha(raw),shared=sha(data))
            freeze(root/'y5c'/f.name,data)
    assert validate_stats(root,groups,b,c)
    rt=runtime.compute(root,groups,models)
    metrics=dict(C=c,B=b,runtime=rt)
    freeze(root/'analysis.json',metrics)
    files=['analysis.json','ledger.jsonl','completed.jsonl','y5b/results.csv','y5b/effects.csv','y5b/distinction.csv',
           'y5c/parents.csv','y5c/children.csv','y5c/rates.csv','manifest.json','version_pairs.csv']
    freeze(root/'verification.json',dict(replay=receipt,independent_primary_checks=True,reader_layout=layout,
          files={n:digest(root/n) for n in files},analysis_code=launch.hashes(root.glob('*.py'))))
    print(encode(dict(selected=models,groups=list(map(len,groups)),verification=digest(root/'verification.json'))))
if __name__=='__main__':analyse()
