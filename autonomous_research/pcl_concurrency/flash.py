"""New four-model benchmark, conditional on a separate native MCP compatibility check."""
import argparse
import asyncio
import json
import re
from email.utils import parsedate_to_datetime

from . import mcp_speed as s
from . import three

DEST=s.HERE/'mcp_flash'
RATES=(8,16,24)
CANDIDATES=('DeepSeek-V4.1-Flash-1214','DeepSeek-Flash')
MAXIMUM=108


class Alternate(s.Meter):
    """Use the same ordered request and native response projection, isolated from the Y4 model list."""
    def __init__(self,root,chosen,**kwargs):
        assert chosen in CANDIDATES
        super().__init__(root,**kwargs)
        self.chosen=chosen

    async def _send(self,rid,kind,q):
        if len(self.ledger.ids)>=MAXIMUM:
            self.end('request_budget')
            raise RuntimeError('budget')
        if q['model'] in three.ACTIVE:
            return await super()._send(rid,kind,q)
        assert q['model']==self.chosen and s.resource_ok()
        assert not self.secret or self.secret not in s.gateway.encode(q)
        timer=self.times[rid]
        token=s.INFO.set(timer)
        timer['begin']=s.STAMP()
        try:
            self.ledger.reserve(rid,kind,q)
            a=dict(rid=rid,time=s.now(),request=json.loads(s.gateway.encode(q)),
                   capacity=self.capacity,active=self.active)
            t0=s.time.monotonic()
            try:
                reply=await self.http.post(s.gateway.BASE+'/chat/completions',json=q)
                a['status']=reply.status_code
                if reply.status_code!=200:
                    a['error']='http_'+str(reply.status_code)
                    ra=reply.headers.get('Retry-After')
                    if ra:
                        try:
                            delay=float(ra) if ra.isdigit() else parsedate_to_datetime(ra).timestamp()-s.time.time()
                        except (TypeError,ValueError,OverflowError):
                            delay=0
                        a['retry_after']=max(0,delay)
                        self.cool=max(self.cool,s.time.monotonic()+a['retry_after'])
                else:
                    body=s.gateway.project(reply.json())
                    public=s.gateway.encode(body)
                    if ((self.secret and self.secret in public) or
                        re.search(r'(?i)https?://(?:localhost|127\.|192\.168\.|10\.\d+\.|172\.(?:1[6-9]|2\d|3[01])\.|llmapi\.)',public)):
                        raise ValueError('private marker')
                    a['response']=body
                    option=body['choices'][0]
                    msg=option['message']
                    if option['finish_reason'] not in ('tool_calls','stop'):
                        a['error']='finish_'+str(option['finish_reason'])
                    elif msg.get('role')!='assistant':
                        a['error']='invalid_role'
                    elif not msg.get('tool_calls') and not (msg.get('content') or '').strip():
                        a['error']='empty_public_response'
            except Exception as exc:
                a['error']=type(exc).__name__
            a['seconds']=round(s.time.monotonic()-t0,4)
            self.adjust(a)
            s.freeze(self.root/'requests'/(rid+'.json'),a)
            self.ledger.finish(a)
            return a
        finally:
            timer['end']=s.STAMP()
            s.INFO.reset(token)
            s.append(self.root/'clock.jsonl',dict(rid=rid,**timer))


def panel(chosen):
    assert chosen in CANDIDATES
    out=[]
    for c in s.sample():
        if c['model']==s.MODELS[1]:
            c=dict(c,model=chosen)
            c['wire']=s.design.wire(s.design.request(c))
        out.append(c)
    return out


def probe_case(chosen):
    c=next(x for x in s.lines(s.design.HERE/'cases.jsonl') if x['case_id']=='W08-M2-time-ZN-approved')
    c.update(model=chosen,id='compat')
    c['wire']=s.design.wire(s.design.request(c))
    return c


def manifest():
    doc=s.spec()
    doc.update(run='pcl-mcp-flash',cap=MAXIMUM,stages=RATES,
               candidates=[m for m in CANDIDATES if m in s.read(s.HERE/'deepseek_catalog.json')['deepseek']])
    doc.pop('settings')
    doc.pop('tasks')
    doc['panels']={m:panel(m) for m in doc['candidates']}
    doc['checks']={m:probe_case(m) for m in doc['candidates']}
    for f in ('flash.py','test_flash.py','FLASH.md','three.py','deepseek_catalog.json','catalog.py'):
        doc['source'][f]=s.sha((s.HERE/f).read_bytes())
    return doc


async def probe(dest,model,case,*,allow=False,transport=None):
    dest.mkdir(exist_ok=False)
    g=Alternate(dest,model,allow=allow,transport=transport)
    g.capacity=1
    try:
        t=await s.y4.episode(case,g,save=False)
        s.freeze(dest/'trajectory.json',t)
        ok=(not t['error'] and t['stop']=='stop' and len(t['api'])==2 and len(t['events'])==1
            and [x['draft_id'] for x in t['state']['records']]==[case['gold']['target']])
        outcome=dict(model=model,passed=ok,stop=t['stop'],error=t['error'],issued=len(g.ledger.ids),
                     halt=g.stop_reason,trace=s.signature(t),ended=s.now())
        s.freeze(dest/'result.json',outcome)
        return outcome,max(5,g.cool-s.time.monotonic(),t.get('retry_after',0))
    finally:
        await g.http.aclose()


async def run(allow):
    if not allow:
        raise PermissionError('real calls require --allow-real')
    complete=s.lines(three.DEST/'batches.jsonl')+s.lines(three.DEST/'skipped.jsonl')
    assert {x['batch'] for x in complete}=={1,2,3,4} and not any(x.get('stop') for x in complete)
    doc=manifest()
    DEST.mkdir(exist_ok=False)
    s.freeze(DEST/'before.json',doc)
    remaining=MAXIMUM
    for model in doc['candidates']:
        outcome,delay=await probe(DEST/model,model,doc['checks'][model],allow=True)
        remaining-=outcome['issued']
        print('MCP probe',json.dumps(outcome),flush=True)
        if outcome['halt']:
            return
        await asyncio.sleep(delay)
        if outcome['passed']:
            break
    else:
        return
    cases=doc['panels'][model]
    mix=[s.MODELS[0],model,*s.MODELS[2:]]
    s.freeze(DEST/'manifest.json',dict(run=doc['run'],mode='real',chosen=model,tasks=cases,
        stages=RATES,settings=[s.gateway.config(m) for m in mix],git=s.BASE,source=doc['source'],cap=remaining,
        before_sha=s.sha((DEST/'before.json').read_bytes())))
    class Budget(Alternate):
        async def _send(self,rid,kind,q):
            if len(self.ledger.ids)>=remaining:
                self.end('request_budget')
                raise RuntimeError('budget')
            return await super()._send(rid,kind,q)
    g=Budget(DEST,model,allow=True)
    try:
        for j,cap in enumerate(RATES,1):
            if j>1:
                await asyncio.sleep(max(5,g.cool-s.time.monotonic()))
            if not s.resource_ok() or s.available()<640+min(cap+4,24)*48:
                s.append(DEST/'skipped.jsonl',dict(batch=j,cap=cap,at=s.now(),free_mib=s.available()))
                continue
            print('Flash mixed MCP',j,model,'cap',cap,'free MiB',s.available(),flush=True)
            result=await s.measure(g,j,cap,cases)
            print(json.dumps(result),flush=True)
            if g.halt or g.paused:
                break
    finally:
        await g.http.aclose()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--allow-real',action='store_true')
    opt=parser.parse_args()
    if not opt.allow_real:
        parser.error('explicit real authorization required')
    asyncio.run(run(opt.allow_real))
