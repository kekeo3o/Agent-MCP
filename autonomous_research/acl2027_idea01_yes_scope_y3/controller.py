"""Independent conversations, native calls, persistent reservations and never replaying writes."""
import argparse, copy, traceback
from .probe import *
from .design import verify,rows,request
from jsonschema import Draft202012Validator

def tracepath(uid,version):
    return HERE/'runs'/f"{uid}-{version}.json"
def start_state(c):
    state=dict(records=[])
    if c['domain']=='ticket':
        state["tickets"]={i['args']['ticket_id']:dict(status="open",messages=[]) for i in c["state"]["items"]}
    return state

def launch(c):
    fixture={k:c["state"][k] for k in ("domain","items")}
    return ServerSpec("office",sys.executable,["-X","utf8","-m","authorization_scope_pilot.server",encode(fixture)],str(ROOT))

async def episode(c,g,version=0,save=True,cap=TURNS):
    uid=c["id"]
    h=copy.deepcopy(c["messages"])
    state=start_state(c)
    tr=dict(id=uid,version=version,started=now(),api=[],events=[],history=h,initial=state,state=state,
            stop='limit',error='turn_limit',first_complete=False)
    def checkpoint(item):
        if save:append(HERE/'journal'/f"{uid}-{version}.jsonl",item)
    checkpoint(dict(start=tr["started"],state=state))
    try:
        async with MCPClient(servers=[launch(c)]) as client:
            tools=schema(client,True)
            assert encode(tools)==encode([dict(type="function",function=t) for t in c['tools']])
            tr["tools"]=tools
            assert sha(httpx.Request('POST',BASE,json=request(c)).content)==c['wire']
            for turn in range(cap):
                item=await g.ask(f'{uid}-{version}-{turn}',c['batch'],
                        dict(**config(c["model"]),messages=h,tools=tools,tool_choice='auto'))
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
    roster=list(rows())
    g=Gateway(allow)
    allowed=set(info['selected'])
    if only:allowed&={only}
    last=Counter();paused=set()
    states={c['id']:existing(c,g) for c in roster}
    pending=[(c,states[c['id']]) for c in roster if type(states[c['id']]) is int and c['model'] in allowed]
    started=time.monotonic()
    previous=len(g.ledger.ids)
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
            requests=len(g.ledger.ids),new_requests=len(g.ledger.ids)-previous,capacity=1 if g.rate_limited else g.capacity,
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
        for j in range(1,6):
            q=deque((c,v) for c,v in pending if c['round']==j)
            if not q:continue
            async def consume():
                while q and not g.halt:
                    c,v=q.popleft()
                    if c['model'] not in paused:await take(c,v)
            # Overlap startup/teardown of the isolated processes; the gateway
            # separately admits at most 2/3/4 simultaneous inference requests.
            await asyncio.gather(*(consume() for _ in range(6)))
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
        append(HERE/'commands.jsonl',dict(start=now(),action=opt.action,only=opt.only,manifest=sha((HERE/'manifest.json').read_bytes())))
        asyncio.run(work(opt.allow_real,opt.only))

