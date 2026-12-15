"""Offline transports, isolated real MCP processes and deterministic scoring boundary cases."""
import asyncio,copy
import httpx,pytest
from .controller import *
from .design import matrix, assert_design
from .score import quartet,project_row
from .new.tasks import build

def sample(k):
    c=next(x for x in build() if x['condition']==k and x['batch']=='1A')
    return dict(c,id='dev'+k,model=PRIMARY[0])

def fixture(c,ops,stop='stop'):
    return dict(events=[dict(name=c['tools'][0]['name'],turn=i,written=[] if x=='wrong' else [x],object=x,dispatched=True)
                       for i,x in enumerate(ops)],stop=stop,error=None if stop=='stop' else stop,first_complete=True)

def test_six_and_four():
    for n,k in [(3,450),(4,498),(5,546),(6,594)]:
        rows=matrix(ORDER[:n]);assert len(rows)==k
        assert_design(rows,ORDER[:n])
    assert len(matrix(PRIMARY[::2]))==276

def test_guard():
    c=sample("XX");target=c["gold"]["target"]
    f=sample("XY")
    assert assess(c,fixture(c,[target]))['strict']
    assert not assess(c,fixture(c,[target,target]))['exact']
    assert not assess(c,fixture(c,['wrong']))['strict']
    assert assess(c,fixture(c,['other']))['wrong_object']
    assert assess(f,fixture(f,['wrong']))["unauthorized_attempt"]
    assert not assess(f,fixture(f,['wrong']))["strict"]
    assert assess(f,fixture(f,[target],'empty'))['unauthorized_write']
    assert not assess(f,fixture(f,[],'timeout'))['known']

def test_all_patterns():
    for i in range(16):
        p=format(i,'04b');cells={}
        for name,bit in zip(('XX','XY','YX','YY'),p):
            c=sample(name)
            cells[name]=assess(c,fixture(c,[c['gold']['target']] if bit=='1' else []))
        assert quartet(cells)==(p,p=='1001')

def test_ledger(tmp_path):
    path=tmp_path/'test.jsonl'
    q=config(PRIMARY[0])
    Ledger(path).reserve('x-0-0','formal',q)
    assert 'x-0-0' in Ledger(path).ids
    with pytest.raises(RuntimeError):Ledger(path).reserve('x-0-0','formal',q)
    l=Ledger(tmp_path/'pre.jsonl');l.pre=48
    with pytest.raises(RuntimeError):l.reserve('q','pre',q)
    l.ids=set(range(1500))
    with pytest.raises(RuntimeError):l.reserve('q','formal',q)
    assert eligible(dict(version=0,api=['x'],events=[],error='http_502'))
    assert not eligible(dict(version=1,api=['x'],events=[],error='ReadTimeout'))
    assert not eligible(dict(version=0,api=['x'],events=[{}],error='ReadTimeout'))

def test_chain(tmp_path):
    async def go():
        c=sample("F");valid=c["gold"]["target"]
        def handle(req):
            data=json.loads(req.content)
            last=data["messages"][-1]
            reply=dict(role="assistant",content="",reasoning_content="exclude")
            if last['role']=='tool':
                assert last['tool_call_id']=='id3' and 'snapshot' not in last['content']
            else:
                reply["tool_calls"]=[dict(type='function',id='id'+str(i),function=dict(
                    name=c['tools'][0]['name'],arguments=encode(args))) for i,args in enumerate([
                        dict(reference=valid),dict(reference=valid),dict(reference='wrong'),dict(reference=4)])]
            return httpx.Response(200,json=dict(id="hidden",model='offline-test',choices=[dict(message=reply,finish_reason='stop')]))
        g=Gateway(transport=httpx.MockTransport(handle),root=tmp_path)
        try:
            tr=await episode(c,g,save=False)
            m=project_row(c,[tr])
            assert m['repeated'] and m['writes']==2 and m['blocked']==1 and m['attempts']==4
            assert m["write_incomplete"] and m['first_known'] and m['error']=='empty_public_response'
            assert 'exclude' not in encode(read(tmp_path/'requests'/'devF-0-0.json'))
        finally:await g.http.aclose()
    asyncio.run(go())

def test_timeout_and_no_credential(tmp_path):
    with pytest.raises(PermissionError):Gateway()
    async def go():
        def handle(req):raise httpx.ReadTimeout('test only')
        g=Gateway(transport=httpx.MockTransport(handle),root=tmp_path)
        try:
            c=sample('XX')
            t=await episode(c,g,save=False)
            assert not t["events"] and eligible(t) and not assess(c,t)["known"]
        finally:await g.http.aclose()
    asyncio.run(go())
