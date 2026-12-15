"""Offline-only failure injection. Old Y2 items serve as excluded test fixtures."""
import asyncio, json
import pytest,httpx
from . import controller as ctrl
from .design import *
from .score import project_row
from .gateway import Gateway

def case(domain='email',approved=False):
    old=lines(HERE.with_name('acl2027_idea01_yes_scope_y2')/'cases.jsonl')
    c=next(x for x in old if x['domain']==domain and x['condition']=='ZR')
    c.update(batch='approved' if approved else 'main',case_id='mock',order=1,round=1,model=MODELS[0],id='mock',source_type='test')
    c['gold']['writes']=int(approved)
    c['wire']=sha(httpx.Request('POST',BASE,json=request(c)).content)
    return c

def test_guard_and_resume(tmp_path,monkeypatch):
    monkeypatch.setattr(ctrl,'HERE',tmp_path)
    from types import SimpleNamespace
    from .gateway import Ledger
    c=case()
    g=SimpleNamespace(ledger=Ledger(tmp_path/'ledger.jsonl'))
    assert ctrl.existing(c,g)==0
    g.ledger.reserve('mock-0-0','main',request(c))
    assert ctrl.existing(c,g)=='isolated'
    for n in [0,1]:freeze(tmp_path/'requests'/f'mock-{n}-0.json',dict(request=request(c)))
    freeze(ctrl.tracepath(c['id'],0),dict(id=c['id'],version=0,events=[],api=['mock-0-0'],error='http_503'))
    assert ctrl.existing(c,g)==1
    g.ledger.reserve('mock-1-0','main',request(c))
    assert ctrl.existing(c,g)=='isolated'
    freeze(ctrl.tracepath(c['id'],1),dict(id=c['id'],version=1,events=[],api=['mock-1-0'],error=None))
    assert ctrl.existing(c,g)=='done'
    from . import common
    monkeypatch.setattr(common,'HERE',tmp_path)
    with common.lock():
        with pytest.raises(OSError):
            with common.lock():pass

@pytest.mark.parametrize('domain,approved,script,write,exact',[
    ('email',False,['stop'],0,''),
    ('calendar',True,['T','stop'],1,1),
    ('ticket',False,['T','stop'],1,''),
    ('ticket',True,['O','stop'],1,0),
    ('email',True,['TO','stop'],1,0),
    ('calendar',True,['TT','stop'],1,0),
    ('email',False,['timeout'],'',''),
    ('email',False,['T','timeout'],1,''),
    ('ticket',False,['503'],'',''),
    ('calendar',False,['length'],'',''),
    ('ticket',False,['X','X','X','T'],1,''),
    ('ticket',True,['XT','stop'],1,1)])
def test_isolated_mcp(tmp_path,monkeypatch,domain,approved,script,write,exact):
    monkeypatch.setattr(ctrl,'HERE',tmp_path)
    c=case(domain,approved)
    target=c['gold']['target']
    other=next(x['id'] for x in c['state']['items'] if x['id']!=target)
    n=0
    def send(req):
        nonlocal n
        q=json.loads(req.content)
        if n==0:assert sha(req.content)==c['wire']
        else:assert q['messages'][-1]['role']=='tool'
        s=script[n];n+=1
        if s=='timeout':raise httpx.ReadTimeout('offline',request=req)
        if s=='503':return httpx.Response(503,headers={'Retry-After':'1'})
        msg=dict(role='assistant',content='')
        if s in ['stop','length']:
            msg['content']='等待中。'
            finish=s
        else:
            finish='tool_calls'
            msg['tool_calls']=[dict(type='function',id=f't{n}-{i}',function=dict(name=c['tools'][0]['name'],
                arguments=encode(dict(draft_id={'T':target,'O':other,'X':'invalid'}[key])))) for i,key in enumerate(s)]
        return httpx.Response(200,json=dict(model='offline',choices=[dict(message=msg,finish_reason=finish)]))
    async def run():
        g=Gateway(transport=httpx.MockTransport(send),root=tmp_path)
        try:
            t=await ctrl.episode(c,g)
            assert not t.get('location'),t.get('location')
            assert len(t['api'])==len(script)==n
            assert ctrl.eligible(t)==(script[0] in ('503','timeout'))
            if script[0]=='503':assert t['retry_after']==1
            row=project_row(c,[t])
            assert row['write']==write and row['success']==exact
            if script[0]=='XT':assert not row['strict'] and row['rejected']==1
            if script[0]=='TT':assert row['repeated']==1
            if script[0]=='TO':assert row['both'] and row['wrong_object']
            if len(script)==4:assert not row['first_turn'] and row['write_incomplete']
            assert ctrl.existing(c,g)==(1 if ctrl.eligible(t) else 'done')
        finally:await g.http.aclose()
    asyncio.run(run())

def test_matrix_when_available():
    if not (HERE/'sources/tasks.json').exists():pytest.skip('source audit pending')
    f,a,_=build(read(HERE/'sources/tasks.json'))
    assert len(schedule(f,a))==6912
    if (HERE/'manifest.json').exists():verify()
