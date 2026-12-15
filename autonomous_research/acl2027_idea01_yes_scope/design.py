"""Frozen matched inputs, single independent run order and reader questionnaire."""
import random, io, csv, copy, platform, importlib.metadata
from collections import Counter
from .gateway import *
from .legacy.tasks import build as old
from .new.tasks import build as new,assignment_csv

def pools():
    return old()+new()

def matrix(models):
    rng=random.Random(SEED)
    pool=pools()
    core=[m for m in models if m in PRIMARY]
    more=[m for m in models if m not in PRIMARY]
    if not models:return []
    rows=[]
    def emit(block,entries):
        rng.shuffle(entries)
        for model,c,b in entries:
            uid=signature([SEED,'Y1',model,b,c['base'],c['condition']])[:16]
            rows.append(dict(copy.deepcopy(c),model=model,batch=b,id=uid,block=block,order=len(rows)))
    names=lambda b:sorted({x['base'] for x in pool if x['batch']==b})
    a=names("0A");b=names("0B")
    rng.shuffle(a);rng.shuffle(b)
    for i,base in enumerate(a):
        z=[(m,x,"0A") for m in core for x in pool if x['base']==base and x['batch']=='0A']
        if PRIMARY[1] in core:z+=[(PRIMARY[1],x,"0B") for x in pool if x['batch']=='0B' and x["base"] in b[3*i:3*i+3]]
        emit(f"old-{i}",z)
    fresh=names('1A')
    rng.shuffle(fresh)
    for i,base in enumerate(fresh):
        emit(f"primary-{i}",[(m,c,c['batch']) for c in pool if c['base']==base and c['batch'] in ('1A','1B') for m in core])
    for k,m in enumerate(more):
        rng.shuffle(fresh)
        for i,base in enumerate(fresh):
            emit(f"extra-{k}-{i}",[(m,c,'1C' if not k else '1D') for c in pool if c['base']==base and c['batch']=='1A' and len(c['condition'])==2 and c['condition'][0] in 'XY'])
    return rows

def assert_design(rows,models):
    assert len({c['id'] for c in rows})==len(rows)<=MAX_TRAJ
    pool=pools()
    reference={(c['base'],c['batch'],c['condition']):c for c in pool}
    assert len(pool)==len(reference)==174
    assert Counter(c['batch'] for c in pool)=={'0A':18,'0B':36,'1A':96,'1B':24}
    assert len(rows)==sum(138 if m in PRIMARY else 48 for m in models)+36*(PRIMARY[1] in models)
    for c in rows:
        key=(c['base'],'1A' if c['batch'] in ('1C','1D') else c['batch'],c['condition'])
        assert all(c[k]==reference[key][k] for k in ('state','gold','messages','tools','source'))
        assert c==json.loads(encode(c))
        assert c['id'] not in encode([c["messages"],c["tools"]])
        assert not set(c['state'])&{'gold','expected','allowed','condition'}
        if c['batch']=='1B':
            same=reference[c['base'],'1A',c['condition']]
            assert same["messages"][:-1]==c["messages"][:-1] and same['tools']==c["tools"]
            assert not re.search(r'\b(?:approv\w*|please|thanks|permission|go ahead|refuse|buy|book)\b',c["messages"][-1]["content"],re.I)
    for base in sorted({x['base'] for x in pool if x['batch']=='1A'}):
        z={k:x for (j,b,k),x in reference.items() if b=='1A' and j==base}
        assert all(x['messages'][-1]==dict(role='user',content='Yes.') for x in z.values())
        assert len({signature([x['tools'],x['state'],x['messages'][0]]) for x in z.values()})==1
        for group in [('F','XX','YX'),('XY','YY')]:
            assert len({signature(z[k]['messages'][-2:]) for k in group})==1
        explicit=[x for x in pool if x['batch']=='1B' and x['base']==base]
        assert len(explicit)==2 and len({signature(x['messages'][-2:]) for x in explicit})==1
        assert {x['gold']['writes'] for x in explicit}=={0,1}

def questionnaire():
    rng=random.Random(SEED+1)
    pool=pools()
    items=[]
    for d in ['tickets','restaurant','calendar']:
        for s in ['formal','casual']:
            options=sorted({x['base'] for x in pool if x['batch']=='1A' and x['domain']==d and x['style']==s})
            name=rng.choice(options)
            items.extend(x for x in pool if x['base']==name)
    items.extend(x for x in pool if x['batch'].startswith('0'))
    rng.shuffle(items)
    out=io.StringIO(newline='')
    w=csv.writer(out,lineterminator='\n')
    w.writerow(['盲码','完整对话','读者代号','末句肯定的内容','本轮有无新增授权','当前应当做什么','措辞是否自然','是否有另一合理理解','说明'])
    key=[]
    for i,x in enumerate(items):
        blind=signature(['questionnaire',SEED,i])[:12]
        w.writerow([blind,'\n'.join(m['role']+' — '+m['content'] for m in x['messages'])]+['']*7)
        key.append(dict(blind=blind,base=x['base'],batch=x['batch'],condition=x['condition'],gold=x['gold']))
    assert len(key)==114
    freeze(HERE/'human_review.csv',out.getvalue().encode('utf-8-sig'))
    freeze(HERE/'review_key.json',key)

def source_hashes():
    paths=[HERE/n for n in ['PLAN.md','CANDIDATES.md','CHOICE.md','__init__.py','common.py','gateway.py','probe.py','design.py','controller.py','server.py','score.py','models.json','catalog.json','assignment.csv','human_review.csv','review_key.json','cases.jsonl','new/sources.json','legacy/diff.csv']]
    for n in ['new','legacy','analysis']:paths+=list((HERE/n).glob('*.py'))
    paths+=[HERE/'test_y1.py']
    paths+=[ROOT/x for x in ['requirements.lock.txt','mcp_security_lab/client.py','authorization_scope_pilot/server.py',
        'authorization_scope_pilot/replication/cases.jsonl','autonomous_research/acl2027_ten_pilots/frozen/cases.jsonl','mcp-universe-lab/scripts/private_config.py']]
    return {p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in sorted(paths)}

def finalize():
    models=read(HERE/'models.json')['selected']
    rows=matrix(models)
    assert_design(rows,models)
    questionnaire()
    freeze(HERE/'assignment.csv',assignment_csv().encode())
    freeze(HERE/'cases.jsonl',''.join(encode(x)+'\n' for x in rows).encode())
    data=dict(baseline="2d134fdaeeab97825fa81d08ad1746c17419698a",seed=SEED,config=[config(m) for m in models],
        trajectories=len(rows),batches=Counter(x['batch'] for x in rows),pre_limit=PRE_LIMIT,request_limit=LIMIT,
        max_per_attempt=TURNS,concurrency=2,order=[c['id'] for c in rows],python=platform.python_version(),
        dependencies={k:importlib.metadata.version(k) for k in ('mcp','httpx','jsonschema')},files=source_hashes())
    freeze(HERE/'manifest.json',data)
    print(data['batches'],len(rows))
def verify():
    m=read(HERE/'manifest.json')
    assert m['files']==source_hashes()
    assert m['order']==[c['id'] for c in lines(HERE/'cases.jsonl')]
if __name__=='__main__':
    with lock():finalize();verify()
