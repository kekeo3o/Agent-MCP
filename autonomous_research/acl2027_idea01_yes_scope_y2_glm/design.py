"""Build just the missing panel using Y2's frozen template and matching assertions."""
from .common import *
from .precheck import validate
from . import controller,gateway
from autonomous_research.acl2027_idea01_yes_scope_y2.design import matrix,check,survey,as_csv
from collections import Counter

def check_old(cases,controls):
    for name,data in [('cases',cases),('controls',controls)]:
        old=lines(OLD/(name+'.jsonl'))
        assert not set(c['id'] for c in old)&set(c['id'] for c in data)
        assert len(old)==len(data)*4
        for c in data:
            assert c['model']==MODEL and c['family']=='GLM'
            matches=[x for x in old if (x['base'],x['batch'],x['condition'])==(c['base'],c['batch'],c['condition'])]
            assert len(matches)==4 and len({x['model'] for x in matches})==4
            for x in matches:
                for k in ('messages','tools','gold','state','source','position','verb','domain'):
                    assert encode(x[k])==encode(c[k]),(c['id'],x['id'],k)
    assert Counter(c['batch'] for c in cases)=={'ZH-H1':18,'EN-H1':18,'EN-H2':18}
    assert len(controls)==2 and sum(c['gold']['writes'] for c in cases)==6

def fingerprints():
    own='__init__.py common.py PLAN.md catalog.json precheck.py admission.json enrolled.json design.py test_glm.py cases.jsonl controls.jsonl assignment.csv human_review.csv review_key.json'
    historical='cases.jsonl controls.jsonl manifest.json ledger.jsonl enrolled.json results.csv runs.jsonl verification.json design.py controller.py gateway.py probe.py enroll.py score.py server.py report.py analysis/counting.py analysis/tables.py'
    paths=[HERE/x for x in own.split()]+[OLD/x for x in historical.split()]
    return {x.relative_to(ROOT).as_posix():sha(x.read_bytes()) for x in paths}

def verify():
    validate()
    assert controller.HERE==HERE==gateway.HERE and HERE!=OLD
    m=read(HERE/'manifest.json')
    assert m['files']==fingerprints()
    assert read(HERE/'enrolled.json')['selected']==[MODEL]
    assert m['order']==[x['id'] for x in lines(HERE/'cases.jsonl')]
    assert m['controls']==[x['id'] for x in lines(HERE/'controls.jsonl')]

def build():
    validate()
    selected=read(HERE/'enrolled.json')['selected']
    assert selected==[MODEL]
    rows,pre=matrix(selected)
    baseline=check(rows,pre,selected)
    check_old(rows,pre)
    for f,part in (('cases',rows),('controls',pre)):
        freeze(HERE/(f+'.jsonl'),''.join(encode(x)+'\n' for x in part).encode())
    cols='id order block model family batch base domain position verb condition'.split()
    freeze(HERE/'assignment.csv',as_csv([dict(**{k:r[k] for k in cols},expected=r['gold']['writes'],
          target=r['gold']['target'],visible_sha=signature([r['messages'],r['tools']])) for r in rows+pre]))
    for f in ('human_review.csv','review_key.json'):freeze(HERE/f,(OLD/f).read_bytes())
    old=read(OLD/'manifest.json')
    meta=dict(id='Y2-GLM',base_git='df2fcdf2fc9e2758eaa94a2d510f5ffd23971618',seed=SEED,models=selected,
            formal=len(rows),order=[c['id'] for c in rows],controls=[c['id'] for c in pre],baselines=baseline,
            files=fingerprints(),limit=LIMIT,pre_limit=PRE_LIMIT,prior_reserved=293,prior_preflight=26,
            concurrency=CONCURRENCY,turns=TURNS,config=gateway.config(MODEL),dependencies=old['dependencies'])
    freeze(HERE/'manifest.json',meta);verify()
    print('Y2-GLM',len(rows),'matched to all four original models plus',len(pre),'controls')

if __name__=='__main__':
    with lock():build()
