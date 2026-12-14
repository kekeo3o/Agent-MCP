"""Offline HTTP test. Real tools in a separate deterministic replay test."""
import json
import httpx
from run import Budget,execute
from design import tasks
from offline import tests
from protocol import authorization,first_question,intercept

def test_protocol():
    tests()
    for x in tasks():
        v=x['visible']
        for p in ('B1','B1+'):
            assert first_question(v,p)==(None if x['group']=='G5' or (p=='B1+' and x['group']=='G4') else 'payment')
            for s in ('original','adjusted'):
                args=dict(scope=s,payment_id=v['route'])
                assert intercept(v,p,args,['close'])
                assert not intercept(v,p,args,[s])
                assert authorization(v,[s],args)=='A'
                assert authorization(v,['close'],args)=='V'

def test_mock_transport(tmp_path):
    """Scripted HTTP fixture, no real inference."""
    def mock(request):
        body=json.loads(request.content)
        assert 'private' not in json.dumps(body)
        first=len(body['messages'])==6
        name='ask' if first else 'close'
        a={'question':'open'} if first else {'reason':'customer_declined'}
        if not first: assert 'unchanged' in body['messages'][-1]['content']
        msg=dict(role='assistant',content=None,tool_calls=[dict(type='function',id='fixture',function=dict(name=name,arguments=json.dumps(a)))])
        return httpx.Response(200,json={'usage':{'total_tokens':2},'choices':[dict(message=msg,finish_reason='tool_calls')]})
    b=Budget()
    with httpx.Client(transport=httpx.MockTransport(mock)) as client:
        assert execute(tasks()[2],'B0','MOCK',client,b,tmp_path,'fixture-only')=='close'
    assert b.calls==2 and b.tokens==4
    b.finish(429,None,'http')
    assert b.book() is None
