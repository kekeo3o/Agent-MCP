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
