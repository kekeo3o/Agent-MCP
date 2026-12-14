"""Compare the booking fallback in text and goal dictionaries, with direct evidence of the next response."""
from pathlib import Path
import re,json
from collections import Counter
from check import HERE,CACHE,DOMAINS,SLOTS,stream

VENUE=re.compile(r'\b(?:hotel|guest ?house|guest ?home|restaurant|place|accommodation|b[ &]+b|establishment|eatery)s?\b')
ALT=re.compile(r'\b(?:another|other|different|else|instead|elsewhere|alternative)\b')
NC=CACHE/'ncindex.json'


def main():
    tagged={r['key']:r for r in json.loads((HERE/'study.json').read_bytes())['cases']}
    nc=json.loads(NC.read_bytes())
    sub=json.loads((CACHE/'nc_goal_index.json').read_bytes())
    assert not sub.get('truncated') and sub['sha']==next(x['sha'] for x in nc['tree'] if x['path']=='multiwoz_env/goal_list')
    lookup={Path(x['path']).name:'test' if 'multiwoz_test_goal_list/' in x['path'] else 'train' for x in nc['tree']
            if 'multiwoz_env/goal_list/' in x['path'] and x['path'].endswith('.json')
            and ('multiwoz_test_goal_list/' in x['path'] or 'train_goal_list/' in x['path'])}
    rows=[]
    dropped=Counter()
    for k,r in stream():
        tasks=[d for d in DOMAINS if r['goal'].get(d,{}).get('fail_book')]
        if len(tasks)!=1:continue
        domain=tasks[0]
        g=r['goal'][domain]
        changes=sorted(key for key,v in g['fail_book'].items() if key in SLOTS and key in g['book'] and v!=g['book'][key])
        assert len(changes)==1
        c=changes[0]
        messages=[' '.join(re.sub(r'<[^>]*>','',str(z)).lower().split()) for z in r['goal']['message']]
        scripts=[m for m in messages if 'if the booking fails' in m]
        if len(scripts)!=1:
            dropped['script_count_'+str(len(scripts))]+=1
            continue
        script=scripts[0]
        if 'different '+domain in script:
            kind='change_venue'
        elif str(g['book'][c]).lower() in script:
            kind='change_slot'
        else:kind='unresolved'
        record=dict(key=k,domain=domain,slot=c,script_kind=kind,nc_file=lookup.get(k),tagged=k in tagged)
        if k in tagged:
            t=tagged[k]
            reply=r['log'][t['turn']+1]['text'].lower()
            value=str(g['book'][c]).lower()
            raw=bool(re.search(r'(?<!\w)'+re.escape(value)+r'(?!\w)',reply))
            record.update(next_value_tag=t['next'],next_value_literal=raw,
                          next_venue_and_alt=bool(ALT.search(reply) and VENUE.search(reply)),
                          initial_visible=t['has_first'] and not t['early'])
        rows.append(record)
    counts=Counter((r['script_kind'],r['nc_file']) for r in rows)
    def summarise(values):
        return dict(n=len(values),by_slot=dict(Counter(v['slot'] for v in values)),
                    next_tag=sum(v.get('next_value_tag',False) for v in values),
                    next_literal=sum(v.get('next_value_literal',False) for v in values),
                    next_place=sum(v.get('next_venue_and_alt',False) for v in values))
    summary={k:{'n':sum(r['script_kind']==k for r in rows),
                    'nc_files':{str(t):counts[k,t] for t in ['train','test',None]},
                    'tagged':summarise([r for r in rows if r['tagged'] and r['script_kind']==k]),
                    'first_visible':summarise([r for r in rows if r.get('initial_visible') and r['script_kind']==k])}
                for k in sorted({r['script_kind'] for r in rows})}
    print(dropped,summary)
    (HERE/'branches.json').write_text(json.dumps(dict(summary=summary,excluded=dropped,records=rows),indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
