"""Offline HTTP tests, with real MCP stdio transport for an isolated probe."""
import asyncio, json, httpx, pytest
from . import probe as p
from .gateway import Gateway,Ledger,config,MODELS,project,key

def test_probe_and_duplicate(tmp_path,monkeypatch):
    monkeypatch.setattr(p,'HERE',tmp_path)
    def send(r):
        q=json.loads(r.content)
        assert 'Authorization' not in r.headers and q['tool_choice']=='auto'
        h=q['messages']
        if len(h)==1:
            arg=h[0]['content'].split()[3]
            msg=dict(role='assistant',tool_calls=[dict(type='function',id='z',function=dict(
                name='lookup_parcel',arguments=json.dumps(dict(parcel=arg))))])
        else:
            assert h[-1]['tool_call_id']=='z'
            msg=dict(role='assistant',content=json.loads(h[-1]['content'])['pickup'])
        return httpx.Response(200,json=dict(model='offline',choices=[dict(
            finish_reason='tool_calls' if len(h)==1 else 'stop',message=msg)]))
    async def run():
        g=Gateway(transport=httpx.MockTransport(send),root=tmp_path)
        try:
            a=await p.single(g,0,'auto')
            assert a['passed'] and len(g.ledger.ids)==2
            assert await p.single(g,0,'auto')==a and len(g.ledger.ids)==2
            with pytest.raises(RuntimeError):
                Ledger(tmp_path/'ledger.jsonl').reserve(a['api'][0]['rid'],'pre',config(MODELS[0]))
        finally:await g.http.aclose()
    asyncio.run(run())

def test_no_real():
    with pytest.raises(PermissionError):key(False)
    assert 'private' not in str(project(dict(choices=[dict(message=dict(
        role='assistant',reasoning_content='private',content='<think>private</think>ok'))])))

def test_limit_and_backoff(tmp_path):
    import time
    async def run():
        active=peak=0
        async def send(req):
            nonlocal active,peak
            active+=1
            peak=max(peak,active)
            await asyncio.sleep(0.003)
            active-=1
            return httpx.Response(200,json=dict(model='offline',choices=[dict(finish_reason='stop',message=dict(role='assistant',content='ok'))]))
        g=Gateway(transport=httpx.MockTransport(send),root=tmp_path)
        try:
            for i,n in enumerate((4,6,8)):
                assert g.capacity==n
                peak=0
                await asyncio.gather(*(g.ask(f'{i}-{j}','M1',config(MODELS[j%4])) for j in range(48)))
                assert peak==n
            a=dict(status=429,retry_after=45)
            g.adjust(a)
            assert g.capacity==4 and g.cool>time.monotonic()+44
            for _ in range(2):
                g.adjust(dict(status=503));g.adjust(dict(status=None))
            assert g.capacity==1
            g.adjust(a)
            assert g.capacity==1
            for i in range(48):g.adjust(dict(status=200))
            assert g.capacity==2
        finally:await g.http.aclose()
    asyncio.run(run())
