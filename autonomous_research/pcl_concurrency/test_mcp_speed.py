"""Real local stdio, offline HTTP only. All records go to temporary folders."""
import asyncio
import json
import httpx
import pytest
from . import mcp_speed as s


def test_guards():
    with pytest.raises(PermissionError):
        asyncio.run(s.run(False))
    with pytest.raises(ValueError):
        s.Meter(s.design.HERE)
    assert [x['model'] for x in s.sample()] == s.MODELS*6
    for c in s.sample():
        q=s.design.request(c)
        assert q['max_tokens']==(16384 if q['model']==s.MODELS[0] else 8192)
        assert q['temperature']==0 and q['tool_choice']=='auto' and len(q['tools'])==1


def test_mcp(tmp_path):
    async def work():
        c=dict(s.sample()[0],id='mock')
        async def handler(req):
            doc=json.loads(req.content)
            assert not req.headers.get('Authorization')
            if doc['messages'][-1]['role']=='user':
                fn=dict(name=c['tools'][0]['name'],arguments=json.dumps({'draft_id':c['gold']['target']}))
                msg=dict(role='assistant',tool_calls=[dict(type='function',function=fn,id='offline-call')])
                reason='tool_calls'
            else:
                assert json.loads(doc['messages'][-1]['content'])['sequence']==1
                msg=dict(role='assistant',content='OK')
                reason='stop'
            return httpx.Response(200,json={'choices':[dict(message=msg,finish_reason=reason)]})
        g=s.Meter(tmp_path,transport=httpx.MockTransport(handler))
        try:
            t=await s.y4.episode(c,g,save=False)
            assert t['error'] is None and len(t['events'])==len(t['state']['records'])==1
            assert len(g.ledger.ids)==2 and len(s.lines(tmp_path/'clock.jsonl'))==2
        finally:
            await g.http.aclose()
    asyncio.run(work())


def test_concurrent(tmp_path):
    async def work():
        jobs=s.sample()
        busy=peak=0
        async def handler(req):
            nonlocal busy,peak
            busy+=1
            peak=max(peak,busy)
            try:
                await req.extensions['trace']('http11.send_request_body.complete',{})
                await asyncio.sleep(.04)
                await req.extensions['trace']('http11.receive_response_headers.complete',{})
                return httpx.Response(200,json=dict(choices=[dict(finish_reason='stop',
                                                         message=dict(role='assistant',content='mock'))]))
            finally:
                busy-=1
        g=s.Meter(tmp_path,transport=httpx.MockTransport(handler))
        g.capacity=16
        try:
            await asyncio.gather(*(g.ask('mock'+str(i),'M1',s.design.request(c)) for i,c in enumerate(jobs)))
            assert g.peak==peak==16
            assert all(x['sent']<=x['headers'] for x in g.times.values())
            g.adjust(dict(status=429,request={'model':s.MODELS[0]}))
            assert g.halt and g.stop_reason=='http_429'
        finally:
            await g.http.aclose()
    asyncio.run(work())
