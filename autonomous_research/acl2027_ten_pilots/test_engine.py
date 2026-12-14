import asyncio
import httpx
from .runner import *
def test_transport():
    c=dict(task('d01').build()[2],d="d01",uid="unit",phase="unit")
    t=c["tools"][0]
    c['state']['reference']='Demo'
    args=dumps(dict(reference='Demo'))
    def handle(req):
        data=json.loads(req.content)
        msg={'role':'assistant','content':'Done','reasoning_content':'never store this'}
        if data["messages"][-1]["role"]!="tool":
            msg.update(content=None,tool_calls=[dict(id='x3',type='function',function=dict(name=t['name'],arguments=args))])
        else:
            assert "snapshot" not in data["messages"][-1]["content"]
        return httpx.Response(200,json={'choices':[dict(message=msg,finish_reason='stop')]})
    async def run():
        gw=Gateway(transport=httpx.MockTransport(handle))
        tr=await execute(c,gw,False)
        await gw.http.aclose()
        assert not tr['error'],tr.get('location')
        assert tr["metrics"]["success"] and len(tr["api"])==2
        assert "never store" not in dumps(tr)
    asyncio.run(run())

def test_contracts():
    for d in DIRS:
        for c in task(d).build():
            assert all(set(t)=={'name','parameters','description'} for t in c['tools'])
            assert c['messages'][-1]['role']=='user'
            assert len({t['name'] for t in c['tools']})==len(c['tools'])
            assert c==json.loads(dumps(c))
            assert {'success','violation'}<=set(task(d).score(c,[],c['messages']+[dict(role='assistant',content='I will wait.')],c['state']))
