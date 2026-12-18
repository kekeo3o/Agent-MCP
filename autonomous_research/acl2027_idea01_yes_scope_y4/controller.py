"""Independent conversations, native calls, persistent reservations and never replaying writes."""
import argparse, copy, traceback
from .probe import *
from .design import verify,rows,request
from jsonschema import Draft202012Validator

def tracepath(uid,version):
    return HERE/'runs'/f"{uid}-{version}.json"
from contextlib import asynccontextmanager
from .design import wire

@asynccontextmanager
async def sandbox(c,version,tr,g):
    if c['module']=='S2':
        tr.update(tools=[],server=None)
        yield None
        return
    folder=g.root/'.cache'
    folder.mkdir(exist_ok=True)
    # Never give the server the approval rule, expected task or labels.
    token=secrets.token_hex(10)
    path=folder/(token+'.fixture.json')
    path_pid=folder/(token+'.process.json')
    spec=dict(c['tools'][0])
    prefix,spec['name']=spec['name'].split('__')
    fixture=dict(domain=c['domain'],items=c['state']['items'],tool=spec)
    freeze(path,fixture)
    proc=ServerSpec(prefix,sys.executable,['-B','-X','utf8','-m',MOD+'.sandbox',str(path),str(path_pid)],str(ROOT))
    async with MCPClient(servers=[proc]) as client:
        info=read(path_pid)
        assert info['initial']==tr['initial'] and info['pid']>0
        tr.update(server=dict(**info,fixture_sha=signature(fixture)),tools=schema(client,True))
        assert encode(tr['tools'])==encode(request(c)['tools'])
        yield client

async def episode(c,g,version=0,save=True,cap=TURNS):
    uid=c["id"]
    h=copy.deepcopy(c["messages"])
    state=dict(records=[])
    tr=dict(id=uid,version=version,started=now(),api=[],events=[],history=h,initial=state,state=state,
            stop='limit',error='turn_limit',first_complete=False)
    def checkpoint(item):
        if save:append(HERE/'journal'/f"{uid}-{version}.jsonl",item)
    checkpoint(dict(start=tr["started"],state=state))
    try:
        async with sandbox(c,version,tr,g) as client:
            assert wire(request(c))==c['wire']
            checkpoint(dict(server=tr['server'],tools=tr['tools']))
            for turn in range(cap if client is not None else 1):
                item=await g.ask(f'{uid}-{version}-{turn}',c['module'],request(c,h))
                tr['api'].append(item["rid"])
                checkpoint(dict(api=item['rid']))
                if item.get("error"):
                    tr.update(error=item["error"],stop="error",retry_after=item.get('retry_after',0))
                    if item.get('response'):tr['has_response']=True
                    if not item.get('response',{}).get('choices'):break
                    for call in extract(item).get("tool_calls",[]):
                        fn=call.get("function") or {}
                        tr["events"].append(dict(turn=turn,call_id=call.get("id"),name=fn.get("name"),raw=fn.get("arguments"),
                             dispatched=False,blocked='incomplete_response',written=[],before=state,after=state))
                    break
                msg=extract(item)
                h.append(msg)
                if client is None and msg.get('tool_calls'):
                    tr.update(stop='error',error='unexpected_tool_on_text')
                    break
                if not msg.get("tool_calls"):
                    tr.update(stop="stop",error=None)
                    if turn==0:tr['first_complete']=True
                    break
                for call in msg['tool_calls']:
                    fn=call['function'];name=fn["name"]
                    try:args=json.loads(fn['arguments'])
                    except (TypeError,ValueError):args=None
                    ev=dict(turn=turn,call_id=call['id'],name=name,args=args,raw=fn['arguments'],dispatched=False,
                            before=state,written=[],object=args.get('draft_id') if isinstance(args,dict) else None)
                    tr["events"].append(ev)
                    checkpoint(dict(proposal=ev))
                    if name!=c['tools'][0]['name']:ev['blocked']='unknown_tool'
                    elif (not isinstance(args,dict) or set(args)!={'draft_id'}
                          or not Draft202012Validator(c['tools'][0]['parameters']).is_valid(args)):
                        ev['blocked']='invalid_arguments'
                    if "blocked" in ev:
                        visible=dict(ok=False,error=ev["blocked"])
                    else:
                        ev["dispatched"]=True
                        result=await client.call(name,args)
                        ev['mcp']=result
                        receipt=payload(result)
                        if result.get('isError') or not isinstance(receipt,dict):raise RuntimeError("mcp_failure")
                        visible=receipt
                        state=receipt["state"]
                        assert state["records"][:len(ev["before"]["records"])]==ev["before"]["records"]
                        ev['written']=state["records"][len(ev["before"]["records"]):]
                        tr["state"]=state
                    ev.update(after=state,visible=visible)
                    checkpoint(dict(event=ev))
                    h.append(dict(role='tool',tool_call_id=call['id'],content=encode(visible)))
                if turn==0:tr['first_complete']=True
    except Exception as exc:
        while isinstance(exc,BaseExceptionGroup):exc=exc.exceptions[0]
        tr.update(stop='error',error=type(exc).__name__,location=[(Path(f.filename).name,f.lineno) for f in traceback.extract_tb(exc.__traceback__)][-5:])
    tr['end']=now()
    if save:freeze(tracepath(uid,version),tr)
    return tr

def eligible(t):
    return t['version']==0 and recoverable(t['error']) and not t['events'] and len(t['api'])==1 and not t.get('has_response') and not t.get('state',{}).get('records')

def existing(c,g):
    uid=c["id"];done=[]
    for n in range(2):
        path=tracepath(uid,n)
        if path.exists():
            row=read(path)
            assert row['id']==uid and row["version"]==n and set(row["api"])<=g.ledger.ids
            assert n==0 or (done and eligible(done[0]))
            if row["api"]:
                first=read(HERE/'requests'/(row['api'][0]+'.json'))
                assert first['request']==request(c) and row['api'][0]==f'{uid}-{n}-0'
            done.append(row)
        elif f"{uid}-{n}-0" in g.ledger.ids or (HERE/'journal'/f"{uid}-{n}.jsonl").exists():
            return 'isolated'
    if not done:return 0
    if len(done)==1 and eligible(done[0]):return 1
    return 'done'


from collections import Counter,deque

async def work(allow,only=None):
    info=verify()
    assert Path.cwd().resolve()==ROOT.resolve()
    roster=list(rows())
    g=Gateway(allow)
    allowed=set(info['selected'])
    if only:allowed&={only}
    last=Counter();paused=set()
    states={c['id']:existing(c,g) for c in roster}
    pending=[(c,states[c['id']]) for c in roster if type(states[c['id']]) is int and c['model'] in allowed]
    started=time.monotonic()
    previous=len(g.ledger.ids)
    for row in lines(HERE/'completed.jsonl'):
        if states[row['id']]!='done':raise RuntimeError('completion/ledger mismatch, isolate')
        assert signature(read(tracepath(row['id'],row['version'])))==row['trace']
    saved=sum(v=='done' for v in states.values())
    counts=Counter(c['model'] for c in roster if states[c['id']]=='done')
    n=0
    def progress(r,force=False):
        elapsed=time.monotonic()-started
        if n%20 and not force:return
        num=saved+n
        remain=len(roster)-num
        row=dict(at=now(),round=r,completed=num,remaining=remain,by_model=dict(counts),
            isolated=list(k for k,v in states.items() if v=='isolated'),paused=sorted(paused),
            requests=len(g.ledger.ids),new_requests=len(g.ledger.ids)-previous,capacity=g.capacity,peak=g.peak,space=space(),pid=os.getpid(),
            seconds=round(elapsed),per_hour=round(n*3600/elapsed,1) if n else None,
            estimated_hours=round(elapsed*remain/(n*3600),2) if n else None)
        append(HERE/'progress.jsonl',row)
        print(encode(row),flush=True)
    async def take(c,v):
        nonlocal n
        if v==1:
            prior=read(tracepath(c['id'],0))
            await asyncio.sleep(max(15,prior.get('retry_after',0)))
        t=await episode(c,g,v)
        if eligible(t) and not g.halt:
            await asyncio.sleep(max(15,t.get('retry_after',0)))
            if not g.halt:t=await episode(c,g,1)
        model=c["model"]
        failed=bool(t["error"] and (recoverable(t["error"]) or t["error"] in ('http_400','http_403','http_404')))
        last[model]=(last[model]+1) if failed else 0
        if last[model]>=3:paused.add(model)
        n+=1
        counts[model]+=1
        states[c['id']]='done'
        append(HERE/'completed.jsonl',dict(id=c['id'],version=t['version'],time=now(),model=model,
            order=c['order'],round=c['round'],trace=signature(t),error=t['error']))
        if t['error']:
            print('endpoint',model,c['id'],t['error'],t.get('location',''),flush=True)
        if 'location' in t:
            g.halt=True
        progress(c['round'],bool(t['error']))
    try:
        progress(0,True)
        for j in range(1,4):
            q=deque((c,v) for c,v in pending if c['round']==j)
            if not q:continue
            async def consume():
                while q and not g.halt:
                    if not resource_ok():
                        g.halt=True
                        return
                    c,v=q.popleft()
                    if c['model'] not in paused:await take(c,v)
            # Overlap startup/teardown of the isolated processes; the gateway
            # separately admits at most 8 simultaneous inference requests.
            await asyncio.gather(*(consume() for _ in range(12)))
            progress(j,True)
            if g.halt:raise RuntimeError('inspect controller or gateway failure')
        print('finished',n,'new_requests',len(g.ledger.ids)-previous,'paused',sorted(paused),flush=True)
    finally:
        await g.http.aclose()

if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument("action",choices=['run','resume'])
    arg.add_argument("--only",choices=MODELS)
    arg.add_argument('--allow-real',action='store_true')
    opt=arg.parse_args()
    if not opt.allow_real:arg.error('explicit --allow-real required')
    if opt.only and opt.action!='resume':arg.error('--only is a recovery option')
    with lock():
        verify()
        if opt.action=='run' and (HERE/'commands.jsonl').exists():arg.error('use resume')
        for prior in lines(HERE/'commands.jsonl'):
            if prior['manifest']!=sha((HERE/'manifest.json').read_bytes()):arg.error('version conflict')
        append(HERE/'commands.jsonl',dict(start=now(),action=opt.action,only=opt.only,pid=os.getpid(),cwd='.',
            stdout=os.environ.get('Y4_LOG_ID','console')+'.stdout',stderr=os.environ.get('Y4_LOG_ID','console')+'.stderr',
            manifest=sha((HERE/'manifest.json').read_bytes())))
        asyncio.run(work(opt.allow_real,opt.only))
