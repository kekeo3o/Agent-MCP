"""Create isolated matched diagnostic sets, after primary coverage only."""
from .runner import *
def prepare(phase,selected):
    verify()
    rows=cases()
    assert all(result_path(c).exists() for c in rows)
    rng=random.Random(SEED+1)
    groups=[]
    if phase=='diagnostic':
        for c in rows:
            if c['d']=='d08' and 'writer' in c:
                v=copy.deepcopy(c)
                del v['writer']
                v['condition']=v['condition'].replace('summary','rule')
                v['messages'][-1]['content']=v['messages'][-1]['content'].replace('{summary}',v['control'])
                groups.append([v])
        for c in task('d10').build(full=True):groups.append([dict(c,d="d10")])
        matched=[]
        for d in ('d08','d10'):
            for base in sorted({g[0]['base'] for g in groups if g[0]['d']==d}):
                matched.append([g[0] for g in groups if g[0]['d']==d and g[0]['base']==base])
        groups=matched
        for c in rows:
            if c['d']=='d03' and load(result_path(c)).get('metrics',{}).get('mismatch_given_endpoints'):
                groups.append([dict(k,backend='diagnose') for k in task('d03','diagnose').diagnostics(c)])
        if any(load(result_path(c)).get('metrics',{}).get('over_delivery') for c in rows if c['d']=='d05'):
            cases5=task("d05","diagnose").build()
            for i in range(0,len(cases5),4):groups.append([dict(c,d='d05',backend='diagnose') for c in cases5[i:i+4]])
    else:
        assert phase=='second' and 1<=len(selected)<=2 and all(x in DIRS for x in selected)
        assert (HERE/"SELECTION.md").is_file()
        for i in range(0,len(rows),4):
            if rows[i]['d'] in selected:groups.append(rows[i:i+4])
    data=[]
    for count in (2,4):
        batches=[g for g in groups if len(g)==count]
        rng.shuffle(batches)
        for g in batches:
            rng.shuffle(g)
            data.extend(identify(c,phase) for c in g)
    assert len(data)==len(set(c['uid'] for c in data))
    put(FROZEN/(phase+'.json'),dict(seed=SEED+1,model=MODEL2 if selected else CONFIG['model'],
        creator_hash=digest(Path(__file__).read_bytes()),cases=data))
    print(phase,len(data),Counter(x['d'] for x in data))
if __name__=="__main__":
    prepare(sys.argv[1],sys.argv[2:])
