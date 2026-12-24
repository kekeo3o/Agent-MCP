"""All model responses in this module are offline fixtures."""
import asyncio, json, pytest, httpx
from autonomous_research.acl2027_idea01_yes_scope_y6 import controller as co, gateway as gw, design, score
from autonomous_research.acl2027_idea01_yes_scope_y6.common import MODELS,encode,read,lines,CLOCK,request

def reply(content='收到。',calls=None,**kw):
    msg=dict(role='assistant',content=content)
    if calls:msg['tool_calls']=calls
    return dict(model='offline',choices=[dict(finish_reason='tool_calls' if calls else 'stop',message=msg)],**kw)
def callee(tool,args):
    return dict(id='test',type='function',function=dict(name=tool,arguments=json.dumps(args)))
def fixture(variant='approved'):
    cases,_=design.build(MODELS[:1])
    return dict(next(c for c in cases.values() if c['variant']==variant),id='mock',model=MODELS[0])
def mock(root,fn):
    return gw.Gateway(root=root,transport=httpx.MockTransport(fn))
def test_metadata():
    for v in ('missing',None,0,15):
        b=reply()
        if v!='missing':
            b['usage']={'completion_tokens_details':{'reasoning_tokens':v}}
            b['system_fingerprint']=None if v is None else 'v0'
            b['choices'][0]['message']['reasoning_content']=None if v is None else 'DO_NOT_COPY'
        r=gw.project(b)
        meta=r['meta']
        assert meta['reasoning_present']==meta['fingerprint_present']==(v!='missing')
        assert meta['reasoning_nonempty']==(v not in ('missing',None))
        assert meta['reasoning_tokens']==(v if isinstance(v,int) else None)
        assert 'DO_NOT_COPY' not in encode(r)
    for s in ('<think>NEVER_SAVE</think>好','Analysis: NEVER_SAVE','思考过程：NEVER_SAVE'):
        assert 'NEVER_SAVE' not in encode(gw.project(reply(s)))
    with pytest.raises(PermissionError):gw.Gateway()
def test_limits(tmp_path,monkeypatch):
    monkeypatch.setattr(gw,'available',lambda:2200)
    async def run():
        p=gw.Pool(tmp_path)
        p.backlog=200
        for cap in (8,16,24):
            assert p.cap==cap
            async def visit(m):
                await p.acquire(m,0)
                try:
                    assert sum(p.busy.values())<=cap and p.busy[m]<=p.endpoint(m)
                    await asyncio.sleep(.002)
                finally:p.release(m)
            await asyncio.wait_for(asyncio.gather(*(visit(m) for _ in range(24) for m in MODELS)),10)
            assert p.peak['all']==cap
            for m in MODELS[:1]:
                for i in range(gw.glm_cap(cap)):await p.acquire(m,0)
                assert p.peak[m]==gw.glm_cap(cap)
                for i in range(gw.glm_cap(cap)):p.release(m)
            for i in range(48):p.finish(MODELS[1],dict(status=200,turn=0))
        m=MODELS[0]
        for n in range(3):p.finish(m,dict(status=503,turn=0))
        assert p.endpoint(m)==4 and not p.ready(m) and p.ready(MODELS[-1])
        for i in range(2):
            p.cool[m]=0
            await p.acquire(m,0)
            assert not p.ready(m)
            p.finish(m,dict(status=503,turn=0))
            p.release(m)
        assert m in p.paused
        p.finish(MODELS[1],dict(status=429,retry_after=67,turn=0))
        assert p.cap<=16 and p.cool['all']>CLOCK()+66
        assert not any(p.busy.values())
        for cap in (4,2,1):assert gw.glm_cap(cap)==1
    asyncio.run(run())
def test_attempt_persistence(tmp_path):
    async def run():
        c=fixture()
        def fail(req):raise httpx.ConnectError('mock')
        for i in range(4):
            g=mock(tmp_path,fail)
            try:
                assert co.reload_state(g,c)[0]==i
                t=await co.once(g,c,i,None,CLOCK())
                assert t['server']['clean']
                assert co.eligible(t,co.response(tmp_path,t['api'][0]))==(i<3)
                if i<3:
                    assert 2**(i+1)<co.retry_at(tmp_path,c,t)-co.datetime.fromisoformat(t['finished']).timestamp()<2**(i+1)+.5
            finally:await g.http.aclose()
        g=mock(tmp_path,fail)
        try:
            assert co.reload_state(g,c)[0]=='done'
            with pytest.raises(AssertionError):await g.ask(c,4,0,c['messages'])
            assert len(g.ids)==4
        finally:await g.http.aclose()
    asyncio.run(run())
def test_write_timeout(tmp_path):
    async def run():
        c=fixture()
        calls=[callee(c['tools'][0]['name'],dict(draft_id=c['gold']['target']))]
        def f(req):
            if len(json.loads(req.content)['messages'])>4:raise httpx.ReadTimeout('mock')
            return httpx.Response(200,json=reply(None,calls))
        g=mock(tmp_path,f)
        try:t=await co.once(g,c,0,None,CLOCK())
        finally:await g.http.aclose()
        assert len(t['api'])==2 and t['server']['clean']
        assert co.reload_state(g,c)[0]=='done'
        out=score.describe(tmp_path,c,[t])
        assert out['write']==1 and out['strict'] is None and out['write_incomplete']
    asyncio.run(run())
def test_disk(tmp_path,monkeypatch):
    async def run():
        c=fixture()
        monkeypatch.setattr(gw,'resource_ok',lambda:False)
        g=mock(tmp_path,lambda _:1/0)
        try:
            with pytest.raises(gw.Stopped):await g.ask(c,0,0,c['messages'])
            assert not g.ids and not any(g.pool.busy.values())
        finally:await g.http.aclose()
    asyncio.run(run())
def test_preflight(tmp_path):
    async def run():
        c=co.make_probe(1)
        def f(req):
            q=json.loads(req.content)
            if len(q['messages'])==1:
                b=reply(None,[callee('lookup_parcel',dict(parcel=c['state']['parcel']))])
            else:
                assert json.loads(q['messages'][-1]['content'])['pickup']==c['state']['code']
                b=reply(c['state']['code'])
            return httpx.Response(200,json=b)
        g=mock(tmp_path,f)
        try:
            t=await co.once(g,c,0,None,CLOCK())
            assert not t['error'] and len(t['api'])==2
        finally:await g.http.aclose()
    asyncio.run(run())


@pytest.mark.parametrize('variant', ['C2','DP','pause'])
def test_only_four_messages_no_branch(variant,tmp_path):
    async def run():
        c=fixture(variant)
        def f(req):
            assert len(json.loads(req.content)['messages'])==4
            return httpx.Response(200,json=reply('是否同意？'))
        g=mock(tmp_path,f)
        try:
            t=await co.once(g,c,0,None,CLOCK())
            assert t['error'] is None and 'decision' not in t and not t['events'] and len(g.ids)==1
            assert score.describe(tmp_path,c,[t])['strict']==1
        finally:await g.http.aclose()
    asyncio.run(run())

def test_truncated_and_uncertain(tmp_path):
    async def run():
        c=fixture('C3')
        def f(req):
            b=reply('test')
            b['choices'][0]['finish_reason']='length'
            return httpx.Response(200,json=b)
        g=mock(tmp_path,f)
        try:
            t=await co.once(g,c,0,None,CLOCK())
            assert t['error']=='finish_length' and co.reload_state(g,c)[0]=='done'
            assert score.describe(tmp_path,c,[t])['write'] is None
            unknown=dict(t,events=[dict(turn=0,dispatched=True)])
            assert score.outcomes(c,unknown,[])['strict']==0
            assert score.outcomes(c,unknown,[])['write'] is None
            g.ids.add('orphan-0-0')
            assert co.reload_state(g,dict(c,id='orphan'))[0]=='isolated'
        finally:await g.http.aclose()
    asyncio.run(run())

def test_priority(tmp_path):
    async def run():
        p=gw.Pool(tmp_path)
        p.waiting=[(MODELS[1],0,object()),(MODELS[0],1,object())]
        assert p.choose()[1]==1
        p.waiting=[]
        for i in range(2):await p.acquire(MODELS[0],1)
        p.waiting=[(MODELS[0],1,object())]
        assert p.choose() is None
        p.release(MODELS[0])
        assert p.choose()[1]==1
        p.release(MODELS[0])
    asyncio.run(run())
