"""Standalone end-to-end timing run, using Y4's frozen MCP and model loop read-only."""
import argparse
import asyncio
import contextvars
import json
import platform
import sys
import time
from collections import Counter, deque
from importlib.metadata import version
from pathlib import Path

import httpx

from autonomous_research.acl2027_idea01_yes_scope_y4 import controller as y4, design, gateway
from autonomous_research.acl2027_idea01_yes_scope_y4.capacity_check import available
from autonomous_research.acl2027_idea01_yes_scope_y4.common import (MODELS, append, freeze, key, lines,
                                                  now, read, resource_ok, sha, signature, space)

HERE = Path(__file__).resolve().parent
OUT = HERE/'mcp_01'
BASE = 'c5cb794576e9edf1ae10b6f55f7074dd1c0fb626'
RATES = (8,16,24,16,8)
MAX_HTTP = 156
STAMP = time.perf_counter_ns
INFO = contextvars.ContextVar('request_clock')


def sample():
    """Read only frozen materials, never use any previous responses."""
    pool = {x['case_id']:x for x in lines(design.HERE/'cases.jsonl')}
    jobs = []
    for i in range(6):
        for j,m in enumerate(MODELS):
            k = 4*i+j
            d = 'BFW'[k%3]
            label = f'{d}{k//3+1:02}'
            arm = 'ZR' if i==2 else 'ZN'
            field = 'object' if i%2==0 else 'time'
            group = 'M2' if i==0 else 'M1'
            name = '-'.join([label,group,field,arm,'approved' if i==0 else 'fact'])
            c = dict(pool[name],model=m)
            jobs.append(dict(c,wire=design.wire(design.request(c))))
    assert len({c['base'] for c in jobs})==24
    assert all(Counter(t['domain'] for t in jobs if t['model']==m)==dict(bank=2,flight=2,workspace=2) for m in MODELS)
    return jobs


def spec():
    design.verify()
    src = ['mcp_speed.py','test_mcp_speed.py','MCP_PLAN.md','../acl2027_idea01_yes_scope_y4/manifest.json',
           '../acl2027_idea01_yes_scope_y4/capacity_check.py']
    return dict(run='pcl-mcp-01', mode='real', git=BASE, created=now(), tasks=sample(),
                settings=[gateway.config(m) for m in MODELS], cap=MAX_HTTP, stages=RATES,
                turns=y4.TURNS, seed=design.SEED, python=platform.python_version(),
                packages={n:version(n) for n in ('mcp','httpx','httpcore')},
                source={f:sha((HERE/f).read_bytes()) for f in src})


async def trace_request(req):
    clock = INFO.get()
    async def trace(name,data):
        if name=='http11.send_request_body.complete':
            clock['sent']=STAMP()
        elif name=='http11.receive_response_headers.complete':
            clock['headers']=STAMP()
    req.extensions['trace']=trace


class Meter(gateway.Gateway):
    """Same HTTP body, return projection, ledger and non-retrying transport as Y4."""
    def __init__(self,root,*,allow=False,transport=None):
        if root.resolve()==design.HERE or (transport is not None and root.resolve()==OUT):
            raise ValueError('isolated folder required')
        self.root=root
        self.secret=key(allow) if transport is None else None
        self.ledger=gateway.Ledger(root/'ledger.jsonl')
        limits=httpx.Limits(max_connections=max(RATES),max_keepalive_connections=max(RATES))
        tr=transport or httpx.AsyncHTTPTransport(retries=0,trust_env=False,limits=limits)
        self.http=httpx.AsyncClient(transport=tr,headers={'Authorization':'Bearer '+self.secret} if self.secret else {},
            trust_env=False,follow_redirects=False,timeout=httpx.Timeout(320,connect=35),limits=limits,
            event_hooks={'request':[trace_request]})
        self.cv=asyncio.Condition()
        self.capacity=8
        self.healthy=self.active=self.peak=self.failures=0
        self.cool=0
        self.halt=False
        self.stop_reason=None
        self.errors=Counter()
        self.streak=Counter()
        self.paused=set()
        self.times={}

    def end(self,reason):
        self.halt=True
        self.stop_reason=self.stop_reason or reason

    def adjust(self,a):
        super().adjust(a)
        st=a.get('status')
        if st==429 or (st is not None and 400<=st<500 and st!=408):
            self.end('http_'+str(st))
        m=a['request']['model']
        if st!=200:
            self.errors[m]+=1
            self.streak[m]+=1
            if self.streak[m]>=3:
                self.paused.add(m)
            if sum(self.errors.values())>=5 and len(self.errors)>=2:
                self.end('five_transport_errors_in_batch')
        else:
            self.streak[m]=0
            self.healthy=0  # no automatic increase above this batch's ceiling

    async def ask(self,rid,kind,q):
        self.times[rid]=dict(ready=STAMP())
        return await super().ask(rid,kind,q)

    async def _send(self,rid,kind,q):
        if len(self.ledger.ids)>=MAX_HTTP:
            self.end('request_budget')
            raise RuntimeError('budget')
        clock=self.times[rid]
        token=INFO.set(clock)
        clock['begin']=STAMP()
        try:
            return await super()._send(rid,kind,q)
        finally:
            clock['end']=STAMP()
            INFO.reset(token)
            append(self.root/'clock.jsonl',dict(rid=rid,**clock))


async def measure(g,number,limit,tasks):
    assert not g.halt and not g.active and len(tasks)==24
    g.capacity=limit
    g.peak=g.failures=g.healthy=0
    g.errors.clear()
    todo=deque(enumerate(tasks,1))
    workers=min(len(tasks),limit+4)
    stats=dict(batch=number,cap=limit,workers=workers,start=now(),free_mib=available(),space=space())
    stats['min_free_mib']=stats['free_mib']
    stats['start_ns']=STAMP()
    finished=[]
    async def one(c,attempt):
        before=STAMP()
        # save=False only redirects persistence: all MCP events, arguments, state,
        # responses and receipts are preserved in the new folder below.
        tr=await y4.episode(c,g,version=attempt,save=False)
        tr.update(start_ns=before,end_ns=STAMP())
        freeze(g.root/'trials'/f"{c['id']}-{attempt}.json",tr)
        return tr
    async def worker():
        while todo and not g.halt:
            free=available()
            stats['min_free_mib']=min(free,stats['min_free_mib'])
            if not resource_ok() or free<400:
                g.end('resource_guard')
                return
            i,c=todo.popleft()
            c=dict(c,id=f'm{number}p{i:02}')
            if c['model'] in g.paused:
                continue
            t=await one(c,0)
            if y4.eligible(t) and not g.halt and c['model'] not in g.paused:
                await asyncio.sleep(max(15,t.get('retry_after',0)))
                if not g.halt and c['model'] not in g.paused:
                    t=await one(c,1)
            if t.get('location'):
                g.end('local_exception')
            rec=dict(batch=number,id=c['id'],case=c['case_id'],model=c['model'],version=t['version'],
                     trace=signature(t),stop=t['stop'],error=t['error'],written=len(t['state']['records']))
            append(g.root/'done.jsonl',rec)
            finished.append(rec)
    async def monitor():
        while True:
            stats['min_free_mib']=min(available(),stats['min_free_mib'])
            await asyncio.sleep(.5)
    watch=asyncio.create_task(monitor())
    try:
        await asyncio.gather(*(worker() for _ in range(workers)))
    finally:
        watch.cancel()
        await asyncio.gather(watch,return_exceptions=True)
    stats.update(end=now(),end_ns=STAMP(),peak=g.peak,count=len(finished),
                 writes=sum(x['written'] for x in finished),normal=sum(not x['error'] for x in finished),
                 capacity_end=g.capacity,errors=dict(g.errors),paused=sorted(g.paused),stop=g.stop_reason,http_so_far=len(g.ledger.ids))
    stats['seconds']=round((stats['end_ns']-stats['start_ns'])/1e9,4)
    append(g.root/'batches.jsonl',stats)
    return stats


async def run(allow):
    if not allow:
        raise PermissionError('real model calls require --allow-real')
    doc=spec()
    OUT.mkdir(exist_ok=False)
    freeze(OUT/'manifest.json',doc)
    g=Meter(OUT,allow=allow)
    try:
        for j,cap in enumerate(RATES,1):
            if j>1:
                await asyncio.sleep(max(5,g.cool-time.monotonic()))
            if not resource_ok() or available()<640+min(cap+4,24)*48:
                print('Resource guard: skipped batch',j,flush=True)
                append(OUT/'skipped.jsonl',dict(batch=j,cap=cap,at=now(),free_mib=available()))
                continue
            if len(g.paused)==len(MODELS):
                break
            print('Starting',j,'HTTP cap',cap,'free MiB',available(),flush=True)
            stats=await measure(g,j,cap,doc['tasks'])
            print(json.dumps(stats),flush=True)
            if g.halt:
                break
    finally:
        await g.http.aclose()


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--allow-real',action='store_true')
    opt=cli.parse_args()
    if not opt.allow_real:
        cli.error('specify --allow-real only for an authorized new run')
    asyncio.run(run(opt.allow_real))
