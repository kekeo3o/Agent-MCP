"""Trace representation agreement. Compare predicate inputs only; no benchmark score inferred."""
from check import HERE,CACHE,stream
from collections import Counter
import json,re


def run():
    src=json.loads((HERE/'branches.json').read_bytes())['records']
    groups={r['key']:r for r in src}
    views={}
    for group in ['train','test']:
        data=json.loads((CACHE/'nc'/(group+'_goal_list.json')).read_bytes())
        for t in data:
            assert t['dial_idx'] not in views
            views[t['dial_idx']]=(group,t)
    details=[]
    for key,row in stream():
        if key not in groups:continue
        record=groups[key]
        c=record['slot']
        d=record['domain']
        g=row['goal'][d]
        init=g['fail_book'][c]
        alt=g['book'][c]
        letters=[' '.join(re.sub('<[^>]*>','',s.lower()).split()) for s in row['goal']['message']]
        primary=any('once you find' in s and 'book' in s and re.search(r'(?<!\w)'+re.escape(init)+r'(?!\w)',s) for s in letters)
        fallback=next(s for s in letters if 'if the booking fails' in s)
        field_mentioned=bool(re.search(r'(?<!\w)'+re.escape(alt)+r'(?!\w)',fallback))
        conditioned=record['script_kind']=='change_venue'
        bucket,t=views.get(key,('absent',None))
        entry=dict(key=key,venue=conditioned,seen_primary=primary,field_mentioned=field_mentioned,nc=bucket)
        if t:
            v=t['goal_dict'].get(d,{})
            entry['same_two_values']=(v.get('fail_book',{}).get(c)==init and v.get('book',{}).get(c)==alt)
            entry['same_venue_clause']=any(('different '+d) in s.lower().replace("'","") for s in t['goal_text'].splitlines() if 'booking fails' in s.lower())
        if record['tagged']:
            i=next(i for i,m in enumerate(row['log']) if i%2 and 'Booking-NoBook' in m['dialog_act'])
            def final(m):
                b=m['metadata'][d]['book']
                return b['booked'],b.get(c)
            booked,value=final(row['log'][-1])
            entry['recorded_booked']=bool(booked)
            entry['last_belief']='first' if value==init else 'alternative' if value==alt else ('other' if value else 'missing')
            if booked:
                entry['recorded_slot']='first' if booked[-1].get(c)==init else 'alternative' if booked[-1].get(c)==alt else 'absent_or_other'
        details.append(entry)
    agg={}
    for val in [True,False]:
        block=[r for r in details if r['venue']==val]
        agg[str(val)]=dict(n=len(block),primary=sum(r['seen_primary'] for r in block),
          mentions=sum(r['field_mentioned'] for r in block),nc=Counter(r['nc'] for r in block),
          nc_joint=sum(r.get('same_two_values',False) and r.get('same_venue_clause')==val for r in block),
          recorded=Counter(r['recorded_slot'] for r in block if r.get('recorded_booked')),
          final_belief=Counter(r['last_belief'] for r in block if r.get('recorded_booked')))
    print(agg)
    (HERE/'follow.json').write_text(json.dumps(dict(summary=agg,records=details),indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    run()
