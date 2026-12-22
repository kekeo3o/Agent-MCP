"""Offline compatibility and endpoint isolation."""
import asyncio
import json
import httpx
import pytest
from . import flash


def test_replacement():
    base=flash.s.sample()
    for m in flash.CANDIDATES:
        other=flash.panel(m)
        assert sum(o['model']==m for o in other)==6
        for a,b in zip(base,other):
            assert a['messages']==b['messages'] and a['tools']==b['tools']
            assert (a['wire']!=b['wire'])==(a['model']==flash.s.MODELS[1])
    with pytest.raises(PermissionError):
        asyncio.run(flash.run(False))


@pytest.mark.parametrize('status',[200,429,503])
def test_probe(tmp_path,status):
    selected=flash.CANDIDATES[0]
    case=flash.probe_case(selected)
    async def mock(req):
        q=json.loads(req.content)
        assert not req.headers.get('Authorization')
        assert q['model']==selected and q['tool_choice']=='auto' and q['max_tokens']==8192
        if status!=200:
            return httpx.Response(status,headers={'Retry-After':'5'})
        if q['messages'][-1]['role']=='user':
            fn=dict(name=case['tools'][0]['name'],arguments=json.dumps({'draft_id':case['gold']['target']}))
            msg=dict(role='assistant',tool_calls=[dict(id='one',type='function',function=fn)])
            finish='tool_calls'
        else:
            assert q['messages'][-1]['role']=='tool' and json.loads(q['messages'][-1]['content'])['sequence']==1
            msg=dict(role='assistant',content='ok')
            finish='stop'
        return httpx.Response(200,json=dict(model='offline',choices=[dict(message=msg,finish_reason=finish)]))
    result,delay=asyncio.run(flash.probe(tmp_path/'mcp',selected,case,transport=httpx.MockTransport(mock)))
    assert result['passed']==(status==200)
    assert result['issued']==(2 if status==200 else 1)
    assert (result['halt'] is not None)==(status==429)
    assert delay>=5
