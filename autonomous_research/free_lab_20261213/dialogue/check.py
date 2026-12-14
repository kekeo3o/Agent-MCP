"""External falsification: MultiWOZ 2.1, labelled Booking-NoBook rather than real backend writes."""
from collections import Counter
from pathlib import Path
import hashlib, json, re, zipfile,io
from urllib.request import urlopen
HERE=Path(__file__).resolve().parent
CACHE=HERE.parent/'.cache'
REV="fe0c8e65cfcd8462bd33c86e35f21addc84ca82b"
URL=f'https://raw.githubusercontent.com/budzianowski/multiwoz/{REV}/data/MultiWOZ_2.1.zip'
BLOB='c30d869f77e86fe2bf19245120e771f28cb32bfa'
DOMAINS=['restaurant','hotel','train']
SLOTS={'day','time','stay','people'}


def stream():
    dest=CACHE/'multi21.zip'
    if not dest.exists():
        dest.write_bytes(urlopen(URL,timeout=90).read())
    data=dest.read_bytes()
    assert hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest()==BLOB
    with zipfile.ZipFile(dest).open('MultiWOZ_2.1/data.json') as f:
        block=[]
        for line in io.TextIOWrapper(f,encoding='utf8'):
            if re.match(r'^    "[^"]+\.json": \{',line):
                assert not block
                block=[line]
            elif block:
                block.append(line)
                if re.match(r'^    \},?\s*$',line):
                    j=json.loads('{'+''.join(block).rstrip().rstrip(',')+'}')
                    yield next(iter(j.items()))
                    block=[]
        assert not block


def acts(utterance,domain,kind):
    return [(key.lower(),v.lower().strip()) for act,args in utterance['dialog_act'].items()
            if act.lower() in [d+'-'+kind for d in (domain,'booking')] for key,v in args if key.lower() in SLOTS]


def identify():
    counts=Counter()
    cases=[]
    for key,row in stream():
        counts['all']+=1
        log=row['log']
        tasks=[d for d in DOMAINS if row['goal'].get(d,{}).get('fail_book')]
        if not tasks:continue
        counts['fail_goal']+=1
        if len(tasks)!=1:
            counts['multiple_fail_domains']+=1
            continue
        domain=tasks[0]
        g=row['goal'][domain]
        script=sorted(k for k,v in g['fail_book'].items() if k in SLOTS and k in g['book'] and v!=g['book'][k])
        counts['script_changes_'+str(len(script))]+=1
        if len(script)!=1:continue
        slot=script[0]
        before=g['fail_book'][slot].lower().strip()
        after=g['book'][slot].lower().strip()
        fail=[i for i,m in enumerate(log) if i%2 and 'Booking-NoBook' in m['dialog_act']]
        if not fail:
            counts['no_tag']+=1
            continue
        if len(fail)>1 or fail[0]+1>=len(log):
            counts['many_or_final_tag']+=1
            continue
        i=fail[0]
        if sum(bool(row['goal'].get(d,{}).get('book')) for d in DOMAINS)!=1:
            counts['more_than_one_booking_domain']+=1
            continue
        prior=[kv for m in log[:i:2] for kv in acts(m,domain,'inform')]
        new=acts(log[i+1],domain,'inform')
        asked=sorted({k for k,v in acts(log[i],domain,'request')})
        fields={k for k,v in new if any(x==k and y!=v for x,y in prior)}
        cases.append(dict(key=key,domain=domain,slot=slot,turn=i,asked=asked,has_first=(slot,before) in prior,
                early=(slot,after) in prior,next=(slot,after) in new,
                transitions=sorted(fields),user_slot_count=len({k for k,v in new})))
    return counts,cases


if __name__=='__main__':
    counts,cases=identify()
    assert counts['all']==10438
    summary={}
    for pool,rows in [('tagged',cases),('first_visible',[r for r in cases if r['has_first'] and not r['early']])]:
        stats=Counter()
        for r in rows:
            stats['n']+=1
            stats['early']+=r['early']
            stats['next']+=r['next']
            stats['multi']+=len(r['transitions'])>1
            status=('no_ask' if not r['asked'] else 'contains' if r['slot'] in r['asked'] else 'other')
            stats[status]+=1
            stats[status+'_next']+=r['next']
        summary[pool]=dict(stats)
    (HERE/'study.json').write_text(json.dumps(dict(url=URL,git_blob=BLOB,counts=counts,summary=summary,cases=cases),indent=2)+'\n',encoding='utf8')
    print(counts,summary)
