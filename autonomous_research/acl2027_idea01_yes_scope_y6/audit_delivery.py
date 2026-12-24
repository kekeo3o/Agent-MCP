"""Offline evidence checks after independent replay, before Git staging."""
from .common import *
from collections import Counter,defaultdict
import re

def build():
    verification=read(HERE/'verification.json')
    assert verification['verified'] and verification['ledger_sha256']==digest(HERE/'ledger.jsonl')
    rows=table(HERE/'results.csv')
    counts=Counter()
    segments=defaultdict(list)
    for r in table(HERE/'segments.csv'):
        segments[r['model']].append(r)
    cells=defaultdict(list)
    meta={}
    for row in rows:
        counts['sent']+=int(row['started']=='True')
        counts['known']+=int(row['write']!='')
        counts['unsent']+=int(row['started']=='False')
        counts['unknown_sent']+=int(row['started']=='True' and row['write']=='')
        counts['normal']+=int(row['normal']=='True')
        counts['retry_sites']+=int(int(row['attempt'] or 0)>0)
        counts['recovered']+=int(int(row['attempt'] or 0)>0 and row['normal']=='True')
        counts['strict_missing']+=int(row['strict']=='')
        counts['post_error']+=int(row['write_incomplete']=='True')
        counts['write_unauthorized_rule']+=int(row['write']=='1' and row['expected']=='0')
        counts['write_approved']+=int(row['write']=='1' and row['expected']=='1')
        if row['started']!='True':continue
        req=read(HERE/'requests'/(row['first_api']+'.json'))
        reply=req.get('response')
        if reply is None:continue
        m=row['model']
        key=(reply.get('model') or '',reply.get('revision') or '',reply.get('meta',{}).get('system_fingerprint') or '')
        matched=[i for i,x in enumerate(segments[m],1) if int(x['seq'])<=req['seq']<=int(x['last_seq'])]
        assert len(matched)==1
        run=segments[m][matched[0]-1]
        assert key==tuple(run[k] for k in ('returned','revision','fingerprint'))
        cell=row['condition']+'_'+row['variant'] if row['module']=='B_MAIN' else row['variant']
        for i in (matched[0],0):
            for b in (cell,'all'):
                cells[m,i,key,b].append(row)
    data=[]
    for (m,i,key,cell),group in sorted(cells.items()):
        data.append(dict(model=m,segment=i,returned=key[0],revision=key[1],fingerprint=key[2],cell=cell,
            positions=len(group),known=sum(r['write']!='' for r in group),writes=sum(r['write']=='1' for r in group),
            strict_known=sum(r['strict']!='' for r in group),strict_pass=sum(r['strict']=='1' for r in group)))
    export_csv(HERE/'segment_outcomes.csv',data)
    assert counts['known']+counts['unknown_sent']==counts['sent']==verification['fixed_sent']
    assert counts['unsent']==verification['not_sent']
    assert counts['write_approved']+counts['write_unauthorized_rule']==verification['formal']['writes']
    assert counts['strict_missing']==verification['formal']['unknown_strict']
    assert counts['known']+counts['unknown_sent']+counts['unsent']==len(rows)
    print(encode(counts))
    checks=read(HERE/'tests_after.json')
    assert checks['passed'] and all(r['code']==0 for r in checks['results'])
    other=read(HERE/'tests_replay.json')
    assert other['code']==0
    freeze(HERE/'delivery_checks.json',dict(counts=counts,tests=checks['results'],additional=[other],
           ledger_sha256=digest(HERE/'ledger.jsonl'),verification_sha256=digest(HERE/'verification.json'),
           version_files={file.name:digest(file) for file in sorted(HERE.glob('*.py'))}))
    for v in data:
        if v['model']==MODELS[1] and v['segment']==0 and v['cell'] in ('all','C2','C3'):
            print(v['fingerprint'],v['cell'],v['positions'],v['writes'],v['known'])


if __name__=='__main__':
    build()
