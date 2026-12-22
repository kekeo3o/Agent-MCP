import asyncio
import json
import httpx
import pytest
from . import bench


def test_workload():
    jobs = bench.schedule()
    assert len(jobs)==160 and jobs==bench.schedule()
    assert len({r['request_sha'] for r in jobs})==160
    assert all('tools' not in x['request'] and x['request']['max_tokens']==256 for x in jobs)
    for j, (c, n) in enumerate(bench.PLAN,1):
        group = [x['request']['model'] for x in jobs if x['batch']==j]
        assert group == list(bench.MODELS)*(n//4)


def test_disallow():
    with pytest.raises(PermissionError):
        asyncio.run(bench.run(False))


def test_peaks():
    assert bench.peak([(2,4),(2,5),(4,8),(None,8),(9,None)])==2
    assert bench.peak([])==0


@pytest.mark.parametrize("status",[200,429,503])
def test_offline(tmp_path,status):
    busy = 0
    high = 0
    async def mock(req):
        nonlocal busy,high
        busy += 1
        high = max(busy,high)
        try:
            sent=req.extensions['trace']
            await sent('http11.send_request_body.complete',{})
            await asyncio.sleep(.02)
            await sent('http11.receive_response_headers.complete',{})
            got=json.loads(req.content)
            num=got['messages'][0]['content'].splitlines()[-1]
            msg=dict(role='assistant',content=num,reasoning_content='excluded')
            return httpx.Response(status,json=dict(model=got['model'],usage={'total_tokens':3},
                choices=[dict(message=msg,finish_reason='stop')]))
        finally:
            busy-=1
    async def work():
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as client:
            return await bench.batch(client,bench.schedule()[4:28],tmp_path/'log','offline-credential')
    result=asyncio.run(work())
    assert high==8 and result['wire_peak']==8 and result['client_peak']==8
    raw=(tmp_path/'log').read_text()
    assert 'offline-credential' not in raw and 'excluded' not in raw
    if status==200:
        assert result['correct']==24 and result['total_tokens']==72 and result['stop'] is None
    elif status==429:
        assert result['n']==8 and result['stop']=='http_429'
    else:
        assert result['n']<=9 and result['stop']=='connection_or_repeated_failure'


def test_raw_filter():
    out={}
    x=dict(choices=[dict(message=dict(role='assistant',content='non-numeric text'),finish_reason='length')])
    assert bench.safe_reply(out,x,'1234','offline-credential')=='finish_length'
    assert 'public' not in out and out['omitted']['length']==16
