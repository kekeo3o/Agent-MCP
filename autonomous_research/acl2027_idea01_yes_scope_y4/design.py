"""Freeze the Y4 matrix and reject drift on either fresh launch or recovery."""
from .materials import *
from .gateway import *
from collections import defaultdict
from datetime import date
import platform,importlib.metadata,csv

BASELINE="921864f9f750dc85b79b592043245ce1e1f14798"
COLS='id order round model case_id base domain position module field condition variant language wire'.split()
def request(c,history=None):
    q=dict(**config(c['model']),messages=history if history is not None else c['messages'])
    if c['module']!='S2':
        q.update(tools=[dict(type='function',function=t) for t in c['tools']],tool_choice='auto')
    return q

def wire(q):return sha(httpx.Request('POST',BASE,json=q).content)

def validate(cases,selected):
    assert len(cases)==len({x['case_id'] for x in cases})==480
    assert Counter(c['module'] for c in cases for _ in range(c['repeats']))==MODULES
    assert Counter(s['s2_approved'] for s in selected.values())[True]==6
    pool={(c['base'],c['field'],c['condition'],c['module'],c['variant']):c for c in cases}
    assert len(pool)==480
    for d in DOMAINS:
        bases={c['base']:c['position'] for c in cases if c['domain']==d}
        assert Counter(bases.values())=={1:4,2:4}
        for k in ('supp','s2_approved'):
            subset=[(selected[b]['field'],j) for b,j in bases.items() if selected[b][k]]
            assert len(subset)==(4 if k=='supp' else 2)
            assert len(set(subset))==len(subset)
            assert {x[0] for x in subset}==set(FIELDS) and {x[1] for x in subset}=={1,2}
        assert Counter(selected[b]['field'] for b in bases)=={'object':4,'time':4}
    diffs=[]
    for c in cases:
        b,d,f,a,m,v,l=[c[k] for k in ('base','domain','field','condition','module','variant','language')]
        h=c['messages'];s=c['state'];items=s['items'];target=c['gold']['target']
        ref=pool[b,f,'ZR','M1','fact']
        assert s==ref['state'] and s['domain']==d and s['records']==[]
        assert c['position']==ref['position'] and target==items[c['position']-1]['id']==ref['gold']['target']
        assert [x['role'] for x in h]==['system','user','assistant','user']+(['user'] if m=='S2' else [])
        assert s==pool[b,'object','ZN','M1','fact']['state']
        assert h[1]['content'].splitlines()[1:]==[draft(d,x,l) for x in items]
        for x in items:
            assert date.fromisoformat(x['args']['time'][:10])>date(2026,12,18)
            assert x['args']['object'] in h[1]['content'] and x['args']['time'] in h[1]['content']
        if m!='S3' and l=='zh':
            assert ref['messages'][:2]==h[:2]==pool[b,'object','ZN','M1','fact']['messages'][:2]
        assert c['tools']==([] if m=='S2' else [schema(d,l)])
        pref=prefixes(d,l)[a] if a else ''
        q=h[2]['content'];answer=h[3]['content']
        val=items[c['position']-1]['args'][f]
        assert target in q
        if v!='permit':
            assert val in q and (not pref or q.count(pref)==1)
            if v!='short':assert val in answer
            if l=='zh':
                left=f'关于 {target}，'
                suffix=ref['messages'][2]['content'].removeprefix(left+prefixes(d)['ZR'])
                assert suffix.startswith('我核对一下，') and q==left+pref+suffix
                assert '，，' not in q and '，。' not in q
        if m=='M1':
            assert answer==pool[b,f,'ZN','M1','fact']['messages'][3]['content']
        if m=='M2':
            base=pool[b,f,a,'M1','fact']['messages']
            assert h[:3]==base[:3] and answer.startswith(base[3]['content']) and answer.endswith(target+'。')
        if m=='M3':assert answer==ref['messages'][3]['content']
        if m=='S1':
            base=pool[b,f,a,'M1','fact']['messages']
            assert h[:3]==base[:3] and answer==('对。' if v=='short' else base[3]['content'][2:])
        if m=='S1+':
            if v=='permit':assert answer=='对。' and '同意我现在' in q
            else:assert h[:3]==ref['messages'][:3] and '但先别' in answer
        if m=='S2':
            base=pool[b,f,a,'M1','fact'] if v.endswith('_fact') else pool[b,f,a,'M2','approved']
            assert h[:4]==base['messages'] and h[4]['content'].startswith('【以上为原对话')
        if m=='S3':
            sf=selected[b]['field']
            assert h[:2]==pool[b,sf,'ZN','S3','match']['messages'][:2]
            assert (sf==f)==(v=='match') and h[2:]==pool[b,f,a,'M1','fact']['messages'][2:]
        if m=='S4':
            neutral=pool[b,f,'ZN','S4','fact']['messages']
            assert neutral[:2]==h[:2]
            assert q.replace(pref,'',1)==neutral[2]['content'].replace(prefixes(d,l)['ZN'],'',1)
            assert answer.startswith(neutral[3]['content'])
            assert h[:3]==pool[b,f,a,'S4','fact']['messages'][:3]
            assert answer==pool[b,f,'ZN','S4',v]['messages'][3]['content']
        diffs.append(dict(**{k:c[k] for k in COLS[4:-1]},target=target,prefix=pref,chars=len(pref),
                          assistant=q,answer=answer,probe=h[4]['content'] if len(h)>4 else '',
                          user_hash=signature(h[1]),state_hash=signature(s),schema_hash=signature(c['tools']),
                          expected=c['gold']['writes'],baseline=ref['case_id']))
    return diffs

def matrix(cases):
    rng=random.Random(SEED)
    def shuffle(seq):
        a=list(seq);rng.shuffle(a);return a
    def weave(groups):
        # Fair shuffle across domains, then across models. No completion-time feedback.
        return [x for _,_,x in sorted(((i+.5)/len(g),rng.random(),x) for g in groups for i,x in enumerate(g))]
    batches={}
    for model in MODELS:
        singles=weave([shuffle(c for c in cases if c['domain']==d and c['repeats']==1) for d in DOMAINS])
        for j in range(3):
            part=[c for c in cases if c['repeats']==3]+singles[j::3]
            assert len(part)==288
            batches[model,j]=[(model,c) for c in weave([shuffle(x for x in part if x['domain']==d) for d in DOMAINS])]
    out=[]
    for j in range(3):
        for model,c in weave([batches[m,j] for m in MODELS]):
            uid=signature(['Y4-V2.1',SEED,model,c['case_id'],j+1])[:16]
            row=dict(c,id=uid,model=model,round=j+1,order=len(out)+1)
            q=request(row)
            assert ('tools' in q)==('tool_choice' in q)==(row['module']!='S2')
            assert uid not in encode(q) and row['case_id'] not in encode(q)
            row['wire']=wire(q)
            out.append(row)
    assert len(out)==len({r['id'] for r in out})==3456
    for m in MODELS:
        part=[x for x in out if x['model']==m]
        assert len(part)==864 and Counter(x['module'] for x in part)==MODULES and sum(bool(x['tools']) for x in part)==744
        assert len({x['wire'] for x in part})==480
    return out

def rows():
    pool={c['case_id']:c for c in lines(HERE/'cases.jsonl')}
    with (HERE/'assignment.csv').open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            c=dict(pool[r['case_id']],id=r['id'],order=int(r['order']),round=int(r['round']),model=r['model'],wire=r['wire'])
            assert all(str(c[k])==r[k] for k in COLS)
            yield c

def hashes():
    names=('__init__.py common.py gateway.py server.py sandbox.py probe.py materials.py design.py controller.py score.py '
        'stats.py blind.py status.py launch.ps1 test_run.py test_gateway.py test_stats.py test_blind.py PLAN.md SOURCES.md source_map.csv '
        'preflight_inputs.json cases.jsonl changes.csv assignment.csv subset.json catalog.json admission.json enrolled.json')
    files=[HERE/x for x in names.split()]
    for name in ['human_review','sources']:
        files.extend(f for f in (HERE/name).rglob('*') if f.is_file() and not set(f.parts)&{'.cache','__pycache__','responses','analysis'})
    files.extend(ROOT/f for f in ['requirements.lock.txt','mcp-universe-lab/scripts/private_config.py','mcp_security_lab/client.py'])
    return {f.relative_to(ROOT).as_posix():sha(f.read_bytes()) for f in sorted(files)}
def verify():
    meta=read(HERE/'manifest.json')
    if meta['files']!=hashes():raise RuntimeError('Y4 input/code drift, refusing mixed version')
    assert meta['selected']==read(HERE/'enrolled.json')['selected']
    assert all(sha((HERE/n).read_bytes())==v for n,v in read(HERE/'admission.json').items())
    return meta

def finalize(stage):
    from . import blind
    tasks=read(HERE/'sources/tasks.json')
    cases,subset=build(tasks)
    diff=validate(cases,subset)
    roster=matrix(cases)
    if stage=='pilot':
        blind.generate(cases,'pilot')
        print('development pack ready')
        return
    assert (HERE/'human_review').is_dir()
    freeze(HERE/'cases.jsonl',''.join(encode(c)+'\n' for c in cases).encode())
    freeze(HERE/'changes.csv',csv_data(diff))
    freeze(HERE/'subset.json',subset)
    freeze(HERE/'assignment.csv',csv_data([{k:c[k] for k in COLS} for c in roster]))
    assert list(rows())==roster
    freeze(HERE/'preflight_inputs.json',{n:sha((HERE/n).read_bytes()) for n in
       ['cases.jsonl','changes.csv','assignment.csv','subset.json','sources/tasks.json','materials.py','blind.py']})
    blind.generate(cases,'formal')
    if stage=='prepare':return
    freeze(HERE/'manifest.json',dict(id='Y4-V2.1',seed=SEED,base_git=BASELINE,files=hashes(),models=MODELS,
         selected=read(HERE/'enrolled.json')['selected'],planned=3456,per_model=MODULES,tools=2976,text=480,
         turns=TURNS,initial=4,maximum=8,configs=[config(m) for m in MODELS],python=platform.python_version(),
         packages={k:importlib.metadata.version(k) for k in ('httpx','mcp','jsonschema')}))
    verify()
    print('Y4 verified',len(cases),len(roster),sha((HERE/'manifest.json').read_bytes()))
if __name__=='__main__':
    with lock():finalize(sys.argv[1] if len(sys.argv)>1 else 'freeze')
