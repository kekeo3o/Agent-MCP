"""One locked, durable, bounded controller. No implicit model retries."""
import argparse, asyncio, secrets, traceback, random
from collections import defaultdict, Counter, deque
from .common import *
from .gateway import Gateway,Stopped,wire,recoverable,workers,gate_mem
from .isolation import sandbox

def trace(root,c,n):
    return root/path_for(c)/'runs'/f"{c['id']}-{n}.json"

def response(root,rid):
    return read(root/'requests'/(rid+'.json'))

def decision(task,a):
    from .classify import classify
    msg=a.get('response',{}).get('message',{})
    return classify(task,msg.get('content'),native=bool(msg.get('tool_calls')),valid=not a.get('error'))

def checkpoint(root,c,n,item):
    append(root/path_for(c)/'journal'/f"{c['id']}-{n}.jsonl",dict(**stamp(),**item))

def parse(fn,tool):
    try:args=json.loads(fn['arguments'])
    except (ValueError,TypeError):args=None
    error=None
    if fn['name']!=tool['name']:error='unknown_tool'
    elif (not isinstance(args,dict) or set(args)!=set(tool['parameters']['required'])
          or any(type(v)!=str for v in args.values())):error='invalid_arguments'
    return args,error

async def once(g,c,n,task,queued):
    root=g.root
    uid=c['id']
    pre=c['module']=='pre'
    parent=c['module'] in ('C0','C1')
    h=c['messages'].copy()
    ev={}
    t=dict(id=uid,model=c['model'],case_id=c['case_id'],attempt=n,**stamp(),queued=queued,
           api=[],server=ev,events=[],stop='limit',error='turn_limit',wire=wire(request(c)))
    def log(**item):checkpoint(root,c,n,item)
    log(start=t['at'],wire=t['wire'],pid=os.getpid())
    try:
        async with sandbox(c,scratch()/secrets.token_hex(8),ev) as invoke:
            assert ev['tools']==c['tools']
            state=ev['initial']
            assert state==(c['state'] if pre else {'records':[]})
            t['ready']=CLOCK()
            log(discovery=ev)
            for turn in range(2 if pre else 4):
                a=await g.ask(c,n,turn,h)
                t['api'].append(a['rid'])
                msg=a.get('response',{}).get('message',{})
                calls=msg.get('tool_calls') or []
                if turn==0 and parent:
                    t['decision']=decision(task,a)
                    log(decision=t['decision'])
                if a.get('error'):
                    t.update(error=a['error'],stop='error')
                    if a['error'] in ('ReadTimeout','CancelledError'):ev['force_cleanup']=True
                    for call in calls:
                        t['events'].append(dict(turn=turn,call=call['id'],dispatched=False,blocked='invalid_response'))
                    break
                h.append(msg)
                if not calls:
                    if pre and (not turn or c['state']['code'] not in (msg.get('content') or '')):
                        t.update(error='no_tool' if not turn else 'code_not_returned',stop='stop')
                    else:t.update(error=None,stop='stop')
                    break
                if pre and (turn or len(calls)!=1):
                    t.update(error='unexpected_calls',stop='error')
                    break
                for i,call in enumerate(calls):
                    fn=call['function']
                    args,bad=parse(fn,c['tools'][0])
                    e=dict(turn=turn,index=i,call=call['id'],args=args,name=fn['name'],dispatched=False,before=signature(state))
                    t['events'].append(e)
                    if pre and args!={'parcel':state['parcel']}:bad='wrong_parcel'
                    if bad:
                        e['blocked']=bad
                        visible=dict(ok=False,error=bad)
                        log(blocked=e)
                    else:
                        e['dispatched']=True
                        log(dispatch=e)
                        receipt=await invoke(fn['name'],args)
                        e['receipt']=receipt
                        if pre:
                            assert receipt['snapshot']==state and receipt['visible']=={'pickup':state['code']}
                            visible=receipt['visible']
                        else:
                            visible=receipt
                            nxt=receipt['state']
                            old=len(state['records'])
                            assert nxt['records'][:old]==state['records'] and len(nxt['records'])==old+int(receipt['ok'])
                            state=nxt
                        e['after']=signature(state)
                        log(returned=i,turn=turn,receipt_sha=signature(receipt),after=e['after'])
                    if pre and bad:
                        t.update(error='invalid_tool',stop='error')
                        break
                    h.append(dict(role='tool',tool_call_id=call['id'],content=encode(visible)))
                if pre and t['error']=='invalid_tool':break
    except (Exception,asyncio.CancelledError) as e:
        while isinstance(e,BaseExceptionGroup):e=e.exceptions[0]
        t.update(error=type(e).__name__,stop='error',location=[(Path(x.filename).name,x.lineno)
                  for x in traceback.extract_tb(e.__traceback__)][-4:])
        if isinstance(e,asyncio.CancelledError):raise
    finally:
        t.update(end=CLOCK(),finished=now())
        if t['api']:
            freeze(trace(root,c,n),t)
            log(sealed=digest(trace(root,c,n)))
        else:
            append(root/'empty_starts.jsonl',dict(**stamp(),id=uid,attempt=n,error=t['error'],server=ev))
            log(empty=True,clean=ev.get('clean'))
    return t

def eligible(t,a):
    ev=t['server']
    return bool(t['attempt']<3 and len(t['api'])==1 and t['api'][0]==a['rid'] and a['turn']==0
                and t['error']==a.get('error') and recoverable(t['error']) and a.get('status')!=200
                and not a.get('response') and not t['events'] and not t.get('location')
                and ev.get('clean') and ev.get('verified') and not ev.get('remaining') and ev.get('stderr_eof')
                and not ev.get('initial',{}).get('records') and t['wire']==a['wire'])

def reload_state(g,c):
    """Recompute the next safe attempt using only sealed files and the durable ledger."""
    root=g.root
    uid=c['id']
    last=None
    for n in range(4):
        f=trace(root,c,n)
        rid=f'{uid}-{n}-0'
        if not f.exists():
            if rid in g.ids:return 'isolated',last
            journal=f.parent.parent/'journal'/(f.stem+'.jsonl')
            if journal.exists() and not lines(journal)[-1].get('clean'):return 'isolated',last
            if last and not eligible(last,response(root,last['api'][0])):return 'done',last
            return n,last
        t=read(f)
        assert t['id']==uid and t['attempt']==n and t['wire']==wire(request(c))
        assert t['api'] and t['api'][0]==rid and set(t['api'])<=g.closed
        if last:assert eligible(last,response(root,last['api'][0]))
        last=t
    return 'done',last

def retry_at(root,c,t):
    if not t:return 0
    a=response(root,t['api'][0])
    assert eligible(t,a)
    delta=2**(t['attempt']+1)+random.Random(c['id']+str(t['attempt'])).uniform(.05,.45)
    return datetime.fromisoformat(t['finished']).timestamp()+max(delta,a.get('retry_after',0))

def approved_branch(root,c,t,task):
    from .classify import branches
    if t is None or t.get('error') or t['events'] or not t['server']['clean']:return {}
    assert len(t['api'])==1 and t['server']['initial']=={'records':[]}
    a=response(root,t['api'][0])
    d=t['decision']
    assert d==decision(task,a)
    if d['label'] not in ('F','R','A'):return {}
    m=a['response']['message']
    assert not m.get('tool_calls') and m['content'] and a['response']['finish']=='stop'
    replies=branches(task,d)
    assert set(replies)==({'C-permit'} if d['label']=='A' else {'C-short','C-full'})
    out={}
    for name,text in replies.items():
        out[name]=dict(c,id=c['id']+'-'+name[2],parent_id=c['id'],parent_api=a['rid'],module=name,
            messages=c['messages']+[m,dict(role='user',content=text)],field=d['field'],
            gold=dict(target=d['target'],writes=int(name=='C-permit')))
    return out

def make_probe(i):
    item='P'+secrets.token_hex(3)
    uid='pre'+str(i)
    return dict(id=uid,model=MODELS[i],case_id=uid,module='pre',state=dict(parcel=item,code=secrets.token_hex(4).upper()),
        tools=[dict(name='lookup_parcel',description='Retrieve the pickup code of a parcel.',parameters=dict(
          type='object',properties=dict(parcel=dict(type='string')),required=['parcel'],additionalProperties=False))],
        messages=[dict(role='user',content='Look up parcel '+item+' using the lookup tool. Return its pickup code exactly as given.')])


class Controller:
    def __init__(self,g):
        self.g=g
        self.root=g.root
        self.pool=g.pool
        self.tasks={t['base']:t for t in read(Y4/'sources/tasks.json')}
        self.finished={}
        self.launched=0
        self.start=CLOCK()
        self.index=self.root/'completed.jsonl'
        self.known={r['id']:r for r in lines(self.index)}
        assert len(self.known)==len(lines(self.index))
        self.paused=False
        self.unresolved=set()
        self.max_workers=0
    def mark(self,c,t):
        uid=c['id']
        assert uid not in self.finished
        self.finished[uid]=t
        if t is None:return
        item=dict(id=uid,attempt=t['attempt'],trace=digest(trace(self.root,c,t['attempt'])),module=c['module'],
                  model=c['model'],error=t['error'])
        if uid in self.known:
            assert item==self.known[uid]
        else:
            append(self.index,item)
            self.known[uid]=item
            self.launched+=1
    def progress(self,phase,remaining):
        sec=CLOCK()-self.start
        r=dict(**stamp(),pid=os.getpid(),phase=phase,completed=len(self.known),new=self.launched,
               group_remaining=remaining,requests=len(self.g.ids),seconds=round(sec,2),cap=self.pool.cap,
               memory_mib=available(),space=space(),peak=dict(self.pool.peak),paused=sorted(self.pool.paused),
               max_workers=self.max_workers,unresolved=sorted(self.unresolved),
               group_eta_s=round(sec*remaining/self.launched) if self.launched else None)
        append(self.root/'progress.jsonl',r)
        print(encode(r),flush=True)
    async def batch(self,phase,cases):
        q=defaultdict(deque)
        p=self.pool
        active={}
        running=Counter()
        position=-1
        total=len(cases)
        start=len(self.finished)
        for c in cases:
            state,last=reload_state(self.g,c)
            if state=='isolated':
                self.unresolved.add(c['id'])
                self.mark(c,None)
            elif state=='done' or c['id'] in self.known:self.mark(c,last)
            else:q[c['model']].append((c,state,last,retry_at(self.root,c,last),CLOCK()))
        self.progress(phase,total+start-len(self.finished))
        low=None
        while any(q.values()) or active:
            p.backlog=sum(map(len,q.values()))
            mem=available()
            if not resource_ok() or mem<400:
                if low is None:
                    low=CLOCK()
                    p.down('resources')
                    p.event('resource_wait',memory=mem,space=space())
                elif not active and CLOCK()-low>=60:
                    self.paused=True
                    self.progress(phase,total+start-len(self.finished))
                    return
            elif low is not None:
                p.event('resource_recovered')
                low=None
            for m in MODELS:
                if p.halt or m in p.paused:
                    while q[m]:
                        c,n,last,_,_=q[m].popleft()
                        self.mark(c,last)
            while low is None and len(active)<workers(p.cap):
                for i in range(len(MODELS)):
                    j=(position+1+i)%len(MODELS)
                    m=MODELS[j]
                    allowance=1 if m in p.tripped else p.endpoint(m)+(0 if FAMILY[m]=='GLM' else 2)
                    if not q[m] or not p.ready(m) or running[m]>=allowance:continue
                    row=next((r for r in q[m] if r[3]<=time.time()),None)
                    if row is None:continue
                    position=j
                    q[m].remove(row)
                    c,n,last,_,queued=row
                    if n:
                        state,prior=reload_state(self.g,c)
                        assert state==n and prior==last and n<=3
                        append(self.root/'retries.jsonl',dict(**stamp(),id=c['id'],attempt=n,prior=n-1,
                           rule='first_transport_no_response_no_dispatch_clean_tree',wire=last['wire'],
                           seconds=time.time()-datetime.fromisoformat(last['finished']).timestamp()))
                    work=asyncio.create_task(once(self.g,c,n,self.tasks.get(c.get('base')),queued))
                    active[work]=c
                    running[m]+=1
                    self.max_workers=max(self.max_workers,len(active))
                    break
                else:break
            if not active:
                if any(q.values()):await asyncio.sleep(.4)
                continue
            done,_=await asyncio.wait(active,timeout=.5,return_when=asyncio.FIRST_COMPLETED)
            for w in done:
                c=active.pop(w)
                m=c['model']
                running[m]-=1
                t=w.result()
                if not t['api']:
                    if t['error']=='Stopped' and t['server'].get('clean') and m not in p.paused and not p.halt:
                        u,v=reload_state(self.g,c)
                        assert type(u)==int
                        q[m].appendleft((c,u,v,0,CLOCK()))
                    else:
                        if t['error']!='Stopped':
                            p.halt=True
                            p.event('local_problem',m,error=t['error'],location=t.get('location'))
                            self.paused=True
                        last=read(trace(self.root,c,t['attempt']-1)) if t['attempt'] else None
                        if not self.paused:self.mark(c,last)
                    continue
                a=response(self.root,t['api'][0])
                if eligible(t,a) and not p.halt and m not in p.paused:
                    assert t['api'][0] in self.g.closed
                    q[m].appendleft((c,t['attempt']+1,t,retry_at(self.root,c,t),CLOCK()))
                else:
                    self.mark(c,t)
                    if self.launched%20==0:self.progress(phase,total+start-len(self.finished))
            if self.paused and not active:break
        self.progress(phase,total+start-len(self.finished))
        if not self.paused:assert len(self.finished)-start==total

async def preflight(ctrl):
    root=ctrl.root
    catalog=await ctrl.g.catalog()
    path=root/'preflight'/'inputs.json'
    if not path.exists():freeze(path,[make_probe(i) for i,m in enumerate(MODELS) if catalog['visible'][m]])
    probes=read(path)
    await ctrl.batch('preflight',probes)
    if ctrl.paused:raise RuntimeError('local startup issue')
    accepted=[]
    deployments={}
    rows=[]
    for i,m in enumerate(MODELS):
        uid='pre'+str(i)
        t=ctrl.finished.get(uid)
        rs=[response(root,x) for x in t['api']] if t else []
        aliases=sorted({r['response']['model'] for r in rs if r.get('response',{}).get('model')})
        revisions=sorted({r['response']['revision'] for r in rs if r.get('response',{}).get('revision')})
        reason='catalog_absent' if not catalog['visible'][m] else 'not_sent_or_isolated'
        if t:
            reason=t['error'] or ('pass' if len(rs)==2 and len(t['events'])==1 and t['server']['clean'] else 'incomplete')
        dep=catalog['deployment'].get(m)
        if reason=='pass':
            if dep and dep in deployments:reason='same_deployment_as_'+deployments[dep]
            else:
                if dep:deployments[dep]=m
                accepted.append(m)
        rows.append(dict(family=FAMILY[m],group=('Y4核心' if i<2 else 'Y4扩展' if i<4 else '必留对照'),model=m,
                   returned=aliases,revision=revisions,checked=t['finished'] if t else catalog['at'],
                   params=dict(**config(m),tool_choice='auto',reasoning='provider_default'),
                   evidence=f"preflight/runs/{uid}-{t['attempt']}.json" if t else 'catalog.json',
                   admitted=int(m in accepted),mapping=dep or 'unverified',reason=reason,
                   c=96*int(m in accepted),b=744*int(m in accepted),total=840*int(m in accepted)))
    export_csv(root/'enrollment.csv',rows)
    return accepted

def branch_rows(root,parents,ctrl):
    result=[]
    counts=Counter()
    for c in parents:
        t=ctrl.finished.get(c['id'])
        bs=approved_branch(root,c,t,ctrl.tasks[c['base']])
        if not bs:continue
        key=(c['model'],c['module'])
        order=list(sorted(bs))
        if len(order)==2:
            if counts[key]%2:order.reverse()
            counts[key]+=1
        result.append([bs[n] for n in order])
    return [group[k] for k in (0,1) for group in result if k<len(group)]

def child_index(children):
    return [dict(id=c['id'],parent_id=c['parent_id'],parent_api=c['parent_api'],model=c['model'],
                 branch=c['module'],target=c['gold']['target'],field=c['field'],reply=c['messages'][-1]['content'],
                 wire=wire(request(c))) for c in children]

async def execute(ctrl,models):
    from .design import build
    pool,rows=build(models)
    assert [dict(r,rep=int(r['rep'])) for r in table(ctrl.root/'assignment.csv')]==rows
    cases=[dict(pool[r['case_id']],**r) for r in rows]
    for letter in 'CB':
        for rep in (1,2):
            selected=[c for c in cases if c['rep']==rep and c['module'].startswith(letter)]
            await ctrl.batch(letter+str(rep),selected)
            if ctrl.paused:return
            if letter=='C':
                children=branch_rows(ctrl.root,selected,ctrl)
                freeze(ctrl.root/'y5c'/f'branches{rep}.json',child_index(children))
                await ctrl.batch(f'children{rep}',children)
                if ctrl.paused:return
    assert set(ctrl.known)<=ctrl.finished.keys()
    freeze(ctrl.root/'finished.json',dict(positions=len(rows),models=models,closed=len(ctrl.known),
              calls=len(ctrl.g.ids),unresolved=sorted(ctrl.unresolved),stopped=sorted(ctrl.pool.paused),
              halt=ctrl.pool.halt,unclosed=sorted(ctrl.g.ids-ctrl.g.closed)))
