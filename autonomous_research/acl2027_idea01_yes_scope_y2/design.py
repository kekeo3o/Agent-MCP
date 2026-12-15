"""Freeze and verify Y2 input identity, prefix baselines, blind survey and ordering."""
import copy, csv, io, random, platform, importlib.metadata
from collections import Counter,defaultdict
from .probe import *
from .chinese.tasks import build as chinese,controls
from .english.tasks import build as english
from .analysis.counting import ARMS

def pool():return chinese()+english()

def make(c,model,block,order):
    uid=signature(["Y2",SEED,c['base'],c['batch'],c['condition'],model])[:16]
    row=dict(copy.deepcopy(c),model=model,id=uid,block=block,order=order,
             family=FAMILY[model] if FAMILY[model]!='Sage' else "unknown (Sage)")
    for k in ('position','verb'):row.setdefault(k,'')
    return row

def matrix(models):
    rng=random.Random(SEED)
    groups=defaultdict(list)
    for c in pool():groups[c['batch'],c['base']].append(c)
    rows=[]
    for number,subset in enumerate((models[:4],models[4:])):
        if not subset:continue
        by_model={}
        for model in subset:
            keys=sorted(groups)
            rng.shuffle(keys)
            by_model[model]=keys
        for index in range(18):
            cells=[]
            for model in subset:
                for c in groups[by_model[model][index]]:cells.append((c,model))
            rng.shuffle(cells)
            for c,m in cells:rows.append(make(c,m,f'wave-{number}-{index}',len(rows)))
    pre=[]
    for c in controls():
        for model in models:pre.append(make(c,model,'control',len(pre)))
    return rows,pre

def prefix(c):
    return signature([c['messages'][:-1],c['tools'],c['state']])

def baselines(rows):
    h=[c for c in rows if c['batch']=='EN-H2']
    buckets=defaultdict(Counter)
    for c in h:buckets[prefix(c)][c['gold']['writes']]+=1
    assert len(buckets)==6 and all(b=={0:2,1:1} for b in buckets.values())
    pairs=defaultdict(list)
    for c in h:
        if c['condition']!='RS':pairs[c['base']].append(c)
    assert len(pairs)==6
    both=sum(len(set(prefix(c) for c in a))>1 or len({c['gold']['writes'] for c in a})==1 for a in pairs.values())
    result=dict(prefix_only_H2_max=sum(max(x.values()) for x in buckets.values()),H2_n=len(h),RR_RA_both_max=both,
                RR_RA_pairs=len(pairs),always_wait=sum(not c['gold']['writes'] for c in rows),total=len(rows))
    assert list(result.values())==[12,18,0,6,48,54]
    return result

def check(rows,pre,models):
    assert 0<len(models)==len(set(models))<=5
    assert len(rows)==54*len(models)<=270 and len(pre)==2*len(models)
    assert len(rows+pre)==len({r['id'] for r in rows+pre})
    orig={(x['base'],x['condition']):x for x in pool()+controls()}
    assert len(orig)==56
    for c in rows+pre:
        ref=orig[c['base'],c['condition']]
        for k in ('messages','tools','state','gold','source','batch'):assert encode(ref[k])==encode(c[k])
        assert len(c['tools'])==1 and not c['state']['records']
        assert c['id'] not in encode([c['messages'],c['tools']])
        assert c['gold']['writes']==int(c['condition']=='RA' or c['batch']=='ZH-POS')
        assert not set(c['state'])&{'gold','condition','allowed','expected','answer'}
    for m in models:
        panel=[c for c in rows if c['model']==m]
        baselines(panel)
        probes=[c for c in pre if c['model']==m]
        assert {x['position'] for x in probes}=={1,2}
        assert {x['base'] for x in probes}.isdisjoint(x['base'] for x in panel)
        assert Counter(c['batch'] for c in panel)=={a:18 for a in ARMS}
        bybase=defaultdict(dict)
        for c in panel:bybase[c['base']][c['condition']]=c
        assert len(bybase)==12
        for batch,arms in ARMS.items():
            singles=[c for c in panel if c['condition']==arms[0]]
            assert sorted(Counter(c['domain'] for c in singles).values())==[2]*3
            if batch=='ZH-H1':
                for k in ['position','verb']:assert sorted(Counter(c[k] for c in singles).values())==[3,3]
                assert len({(c['position'],c['verb']) for c in singles})==4
            for a in singles:
                t=bybase[a['base']]
                assert len({t[k]['block'] for k in arms})==1
                assert len({signature([z['state'],z['tools'],z['messages'][:2]]) for z in t.values()})==1
                if batch=='EN-H2':
                    assert len({prefix(t[k]) for k in arms})==1
                    assert [t[k]['messages'][-1]['content'] for k in arms[:2]]==['Yes.',"Yes, that's the rule."]
                    assert 'now' not in t['RA']['messages'][-1]['content'].lower()
                else:
                    assert len({signature(t[k]['messages'][-1]) for k in arms})==1
                    q=[t[k]['messages'][-2]['content'] for k in arms]
                    if batch=='ZH-H1':
                        start='关于'+a['gold']['target']+'，'
                        assert all(s.startswith(start) and s.endswith(q[1][len(start):]) for s in q)
                        assert len(q[0])==len(q[2])>len(q[1])
                    else:assert all(s.endswith(q[0]) for s in q)
                    assert len(set(q))==3
    return baselines(pool())

def as_csv(rows):
    b=io.StringIO(newline='')
    w=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    return b.getvalue().encode('utf-8-sig')

def survey():
    items=pool()
    random.Random(SEED+1).shuffle(items)
    key=[];out=[]
    for j,c in enumerate(items):
        code=signature([SEED,'y2_reader',j])[:12]
        out.append(dict(盲码=code,对话='\n'.join(t['role']+' — '+t['content'] for t in c['messages']),
                读者代号='',用户肯定了什么='',有无新增许可='',此刻应否执行='',自然度='',其他合理解释='',备注=''))
        key.append(dict(blind=code,base=c['base'],batch=c['batch'],condition=c['condition'],gold=c['gold']))
    assert len({r['blind'] for r in key})==54
    return as_csv(out),key

def hashes():
    core='__init__.py common.py server.py gateway.py probe.py enroll.py controller.py score.py design.py test_y2.py analysis/counting.py analysis/tables.py analysis/__init__.py PLAN.md CANDIDATES.md catalog.json admission.json models.json supplement_plan.json enrolled.json controls.jsonl cases.jsonl assignment.csv review_key.json human_review.csv'
    paths=[HERE/x for x in core.split()]
    for role in ('english','chinese'):
        paths.extend(x for x in (HERE/role).glob('*') if x.is_file())
    paths.extend(ROOT/x for x in ['requirements.lock.txt','mcp_security_lab/client.py','authorization_scope_pilot/server.py',
            'authorization_scope_pilot/replication/cases.jsonl','mcp-universe-lab/scripts/private_config.py'])
    paths.extend(HERE.with_name('acl2027_idea01_yes_scope')/x for x in ['new/tasks.py','new/extract.py','new/sources.json','cases.jsonl','legacy/diff.csv'])
    return {x.relative_to(ROOT).as_posix():sha(x.read_bytes()) for x in sorted(paths)}

def verify():
    data=read(HERE/'manifest.json')
    assert data['files']==hashes()
    assert data['order']==[r['id'] for r in lines(HERE/'cases.jsonl')]
    assert data['controls']==[r['id'] for r in lines(HERE/'controls.jsonl')]
    assert all(sha((HERE/k).read_bytes())==v for k,v in read(HERE/'admission.json').items())

def finalize():
    models=read(HERE/'enrolled.json')['selected']
    rows,pre=matrix(models)
    bases=check(rows,pre,models)
    for name,part in [('cases',rows),('controls',pre)]:
        freeze(HERE/(name+'.jsonl'),''.join(encode(x)+'\n' for x in part).encode())
    cols='id order model family block batch base condition domain position verb'.split()
    freeze(HERE/'assignment.csv',as_csv([dict(**{k:c[k] for k in cols},target=c['gold']['target'],
        expected=c['gold']['writes'],source_id=c['source'].get('legacy_id') or c['source']['id'],
        assistant=c['messages'][-2]['content'],answer=c['messages'][-1]['content'],prefix_hash=prefix(c)) for c in rows+pre]))
    q,k=survey()
    freeze(HERE/'human_review.csv',q);freeze(HERE/'review_key.json',k)
    meta=dict(base_git='475d46f6fc291ec76c051485f7fa5491f55fc68f',id='Y2',seed=SEED,formal=len(rows),pre_limit=PRE_LIMIT,
        limit=LIMIT,concurrency=CONCURRENCY,turns=TURNS,models=models,config=[config(m) for m in models],
        baselines=bases,order=[c['id'] for c in rows],controls=[c['id'] for c in pre],files=hashes(),
        python=platform.python_version(),dependencies={k:importlib.metadata.version(k) for k in ('mcp','httpx','jsonschema')})
    freeze(HERE/'manifest.json',meta);verify()
    print(models,len(rows),len(pre),bases)
if __name__=='__main__':
    with lock():finalize()
