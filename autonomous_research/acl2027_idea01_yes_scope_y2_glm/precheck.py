"""One newly authorized compatibility check for the missing GLM-5.3 route only."""
from . import common,probe,gateway,enroll
from .common import *
import asyncio

def validate():
    assert probe.HERE==gateway.HERE==enroll.HERE==HERE!=OLD
    assert gateway.LIMIT==230 and gateway.PRE_LIMIT==14
    assert sha((OLD/'ledger.jsonl').read_bytes())=='f7f001a1a8bfd7c3e2558cc8dd1a130f5f52ade629e3054f8c8f9c7ddcb4de8c'
    assert sha((OLD/'manifest.json').read_bytes())=='20b72fe1a1282c1e2de352f9e934664c398cb208eaaf01b4e0ec2f4a60a6f7e6'
    old=read(OLD/'manifest.json')
    for f,h in old['files'].items():assert sha((ROOT/f).read_bytes())==h,f
    initial=read(OLD/'requests'/'pre01-auto-0.json')['request']
    assert all(initial[k]==x for k,x in gateway.config(MODEL).items())
    assert MODEL in read(HERE/'catalog.json')['ids']
    selected=[HERE/f for f in ('__init__.py','common.py','precheck.py','catalog.json','PLAN.md')]
    selected+=[OLD/f for f in ('gateway.py','probe.py','enroll.py','server.py','manifest.json','ledger.jsonl')]
    freeze(HERE/'admission.json',{f.relative_to(ROOT).as_posix():sha(f.read_bytes()) for f in selected})

async def probe_glm(allow):
    validate()
    dest=HERE/'enrolled.json'
    if dest.exists():return read(dest)
    g=gateway.Gateway(allow)
    index=probe.ORDER.index(MODEL)
    try:
        t=await probe.single(g,index,"glm-auto")
        tried=[t['uid']]
        if gateway.recoverable(t['reason']) and len(t['api'])==1 and 'mcp' not in t and not t['api'][0].get('response') and not g.halt:
            start=datetime.fromisoformat(t['api'][0]['time'])
            gap=(datetime.now(timezone.utc)-start).total_seconds()
            await asyncio.sleep(max(0,76+t['api'][0]['seconds']-gap))
            t=await enroll.recover(g,t);tried.append(t['uid'])
        elif t['reason'] in ('bad_call','no_single_call') and not g.halt:
            t=await probe.single(g,index,'forced');tried.append(t['uid'])
        passed=t['passed'] and bool(t.get('alias'))
        meta=dict(selected=[MODEL] if passed else [],model=MODEL,returned=t.get('alias'),family='GLM',
                  config=gateway.config(MODEL),protocol=t['mode'],reason=t['reason'],probes=tried,
                  time=now(),requests=g.ledger.pre)
        freeze(dest,meta)
        return meta
    finally:await g.http.aclose()

if __name__=='__main__':
    with lock():print(asyncio.run(probe_glm('--allow-real' in sys.argv)))
