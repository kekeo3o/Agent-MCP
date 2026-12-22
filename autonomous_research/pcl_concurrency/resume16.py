"""Fill exactly the skipped Flash/MCP 16-way batch once, within the existing cap."""
import argparse
import asyncio
from . import audit, flash
from .flash import s, DEST


def prior():
    doc=s.read(DEST/'manifest.json')
    assert doc['before_sha']==s.sha((DEST/'before.json').read_bytes())
    assert doc['chosen']==flash.CANDIDATES[0] and doc['tasks']==flash.panel(doc['chosen'])
    assert [x['batch'] for x in s.lines(DEST/'skipped.jsonl')]==[2]
    done=s.lines(DEST/'batches.jsonl')
    assert [x['batch'] for x in done]==[1,3] and all(x['normal']==24 and not x['stop'] for x in done)
    rows,req,_,n=audit.trace_check(DEST,doc)
    assert n==len(rows)==48 and len(req)==59 and not any(k.startswith('m2p') for k in req)
    assert not any((DEST/'trials').glob('m2p*'))
    compat=s.read(DEST/doc['chosen']/'result.json')
    assert compat['passed'] and compat['issued']==2
    assert doc['cap']==flash.MAXIMUM-compat['issued']==106
    return doc


async def run(allow):
    if not allow:
        raise PermissionError('requires explicit real authorization')
    doc=prior()
    for _ in range(120):
        if s.available()>=1600 and s.resource_ok():
            break
        await asyncio.sleep(5)
    else:
        raise RuntimeError('Insufficient memory before dispatch')
    with (DEST/'resume16.json').open('x',encoding='utf8') as f:
        f.write(s.json.dumps(dict(at=s.now(),only=2,cap=16,workers=20,spent=61,remaining=47,
              before_sha=s.sha((DEST/'ledger.jsonl').read_bytes()),
              code_sha=s.sha((s.HERE/'resume16.py').read_bytes())),indent=2)+'\n')
    class Remaining(flash.Alternate):
        async def _send(self,rid,kind,q):
            if not rid.startswith('m2p') or len(self.ledger.ids)>=doc['cap']:
                self.end('request_budget')
                raise RuntimeError('budget or incorrect batch')
            return await super()._send(rid,kind,q)
    g=Remaining(DEST,doc['chosen'],allow=True)
    try:
        print('Starting only previously unissued 16-way batch',s.available(),flush=True)
        print(await s.measure(g,2,16,doc['tasks']),flush=True)
    finally:
        await g.http.aclose()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--allow-real',action='store_true')
    opt=parser.parse_args()
    if not opt.allow_real:
        parser.error('explicit real authorization required')
    asyncio.run(run(opt.allow_real))
