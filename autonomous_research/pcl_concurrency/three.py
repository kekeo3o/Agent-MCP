"""Matched active-provider calibration after model-level 503s. No replay of the first batch."""
import argparse
import asyncio

from . import mcp_speed as s
from .bench import CAP

DEST=s.HERE/'mcp_02'
RATES=(8,16,24,8)
ACTIVE=(s.MODELS[0],s.MODELS[2],s.MODELS[3])
BUDGET=131
SEED=20261222


def already_sent():
    prior=0
    for folder,key in [(s.HERE/'real_01','id'),(s.OUT,'rid')]:
        rows=s.lines(folder/'ledger.jsonl')
        start={r[key] for r in rows if r['event']=='reserve'}
        assert len(rows)==2*len(start) and start=={r[key] for r in rows if r['event']=='return'}
        prior+=len(start)
    return prior


def sample():
    src=s.sample()
    # For each domain the two formerly missing slots are replaced by new cases.
    # Keep six original first prompts per active endpoint unchanged.
    alts={'F':iter([ACTIVE[0],ACTIVE[2]]),'B':iter([ACTIVE[1],ACTIVE[0]]),'W':iter([ACTIVE[2],ACTIVE[1]])}
    # Original DeepSeek slot order F,W,B,F,W,B. All three get an additional approval and fact.
    pool={c['case_id']:c for c in s.lines(s.design.HERE/'cases.jsonl')}
    out=[]
    for idx,c in enumerate(src):
        if c['model'] in ACTIVE:
            out.append(c)
            continue
        model=next(alts[c['base'][0]])
        phase='M2' if idx<12 else 'M1'
        field='time' if c['field']=='object' else 'object'
        name='-'.join([c['base'],phase,field,'ZN','approved' if phase=='M2' else 'fact'])
        new=dict(pool[name],model=model)
        out.append(dict(new,wire=s.design.wire(s.design.request(new))))
    assert len(out)==len({c['base'] for c in out})==24
    for m in ACTIVE:
        jobs=[j for j in out if j['model']==m]
        assert len(jobs)==8 and sum(t['gold']['writes'] for t in jobs)==2
        assert sorted(s.Counter(t['domain'] for t in jobs).values())==[2,3,3]
    return out


class RestrictedMeter(s.Meter):
    async def _send(self,rid,kind,q):
        assert q['model'] in ACTIVE
        if len(self.ledger.ids)>=BUDGET:
            self.end('request_budget')
            raise RuntimeError('request_budget')
        return await super()._send(rid,kind,q)


async def run(allow):
    if not allow:
        raise PermissionError('requires --allow-real')
    assert already_sent()+BUDGET==CAP
    doc=s.spec()
    doc.update(run='pcl-mcp-02',tasks=sample(),stages=RATES,settings=[s.gateway.config(m) for m in ACTIVE],
               cap=BUDGET,previous_http=already_sent(),excluded=s.MODELS[1])
    for f in ('three.py','THREE.md','test_three.py','bench.py','mcp_01/ledger.jsonl','real_01/ledger.jsonl'):
        doc['source'][f]=s.sha((s.HERE/f).read_bytes())
    DEST.mkdir(exist_ok=False)
    s.freeze(DEST/'manifest.json',doc)
    g=RestrictedMeter(DEST,allow=True)
    try:
        for j,cap in enumerate(RATES,1):
            if j>1:
                await asyncio.sleep(max(5,g.cool-s.time.monotonic()))
            reason=None
            if BUDGET-len(g.ledger.ids)<34:
                reason='less_than_34_remaining'
            elif not s.resource_ok() or s.available()<640+min(cap+4,24)*48:
                reason='resource_guard'
            if reason:
                s.append(DEST/'skipped.jsonl',dict(batch=j,cap=cap,reason=reason,at=s.now(),free_mib=s.available()))
                print('skip',j,reason,flush=True)
                continue
            print('MCP mix',j,'global HTTP limit',cap,'free MiB',s.available(),flush=True)
            stats=await s.measure(g,j,cap,doc['tasks'])
            print(s.json.dumps(stats),flush=True)
            if g.halt or len(g.paused)==len(ACTIVE):
                break
    finally:
        await g.http.aclose()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--allow-real',action='store_true')
    opt=parser.parse_args()
    if not opt.allow_real:
        parser.error('real calls require --allow-real')
    asyncio.run(run(opt.allow_real))
