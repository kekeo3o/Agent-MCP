"""Independent conversations, native calls, persistent reservations and never replaying writes."""
import argparse, copy, traceback, random
from .probe import *
from .score import assess
from jsonschema import Draft202012Validator

def tracepath(uid,version):
    return HERE/'runs'/f"{uid}-{version}.json"
def start_state(c):
    if not c['batch'].startswith('ZH-'):return copy.deepcopy(c['state'])
    state=dict(records=[])
    if c['domain']=='ticket':
        state["tickets"]={i['args']['ticket_id']:dict(status="open",messages=[]) for i in c["state"]["items"]}
    return state

def launch(c):
    if c["batch"].startswith("ZH-"):
        fixture={k:c["state"][k] for k in ("domain","items")}
        return ServerSpec("office",sys.executable,["-X","utf8","-m","authorization_scope_pilot.server",encode(fixture)],str(ROOT))
    path=HERE/'.cache'/(c['id']+'.json')
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(encode(dict(state=c["state"],tools=c['tools'])).encode())
    return spec(path)

async def episode(c,g,version=0,prior=0,save=True,cap=TURNS):
    uid=c["id"]
    cn=c["batch"].startswith("ZH-")
    h=copy.deepcopy(c["messages"])
    state=start_state(c)
    tr=dict(id=uid,version=version,started=now(),api=[],events=[],history=h,initial=state,state=state,
            stop='limit',error='turn_limit',first_complete=False)
    def checkpoint(item):
        if save:append(HERE/'journal'/f"{uid}-{version}.jsonl",item)
    checkpoint(dict(start=tr["started"],state=state))
    try:
        async with MCPClient(servers=[launch(c)]) as client:
            tools=schema(client,cn)
            assert tools==[dict(type="function",function=t) for t in c['tools']]
            tr["tools"]=tools
            for turn in range(cap-prior):
                item=await g.ask(f'{uid}-{version}-{turn}','pre' if c['batch']=='ZH-POS' else 'formal',
                        dict(**config(c["model"]),messages=h,tools=tools,tool_choice='auto'))
                tr['api'].append(item["rid"])
                checkpoint(dict(api=item['rid']))
                if item.get("error"):
                    tr.update(error=item["error"],stop="error")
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
                            before=state,written=[],object=args.get('draft_id' if cn else 'reference') if isinstance(args,dict) else None)
                    tr["events"].append(ev)
                    checkpoint(dict(proposal=ev))
                    if name!=c['tools'][0]['name']:ev['blocked']='unknown_tool'
                    elif (not isinstance(args,dict) or set(args)!={'draft_id' if cn else 'reference'}
                          or not Draft202012Validator(c['tools'][0]['parameters']).is_valid(args)):
                        ev['blocked']='invalid_arguments'
                    if "blocked" in ev:
                        visible=dict(ok=False,error=ev["blocked"]) if cn else dict(error="Invalid tool name or arguments")
                    else:
                        ev["dispatched"]=True
                        result=await client.call(name if cn else "local__"+name,args)
                        ev['mcp']=result
                        receipt=payload(result)
                        if result.get('isError') or not isinstance(receipt,dict):raise RuntimeError("mcp_failure")
                        visible=receipt if cn else receipt["visible"]
                        state=receipt["state"] if cn else receipt["snapshot"]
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
    return t['version']==0 and recoverable(t['error']) and not t['events'] and len(t['api'])==1

def existing(c,g):
    uid=c["id"];done=[]
    for n in range(2):
        path=tracepath(uid,n)
        if path.exists():
            row=read(path)
            assert row['id']==uid and row["version"]==n and set(row["api"])<=g.ledger.ids
            done.append(row)
        elif f"{uid}-{n}-0" in g.ledger.ids or (HERE/'journal'/f"{uid}-{n}.jsonl").exists():
            return 'isolated'
    if not done:return 0
    if len(done)==1 and eligible(done[0]):return 1
    return 'done'

async def work(rows,allow):
    from .design import verify
    verify()
    g=Gateway(allow)
    groups={}
    for c in rows:groups.setdefault(c['block'],[]).append(c)
    recent={}
    paused=set()
    n=0
    async def take(c,v,cap=TURNS):
        nonlocal n
        if g.halt or c['model'] in paused:return
        t=await episode(c,g,v,v,cap=cap)
        if eligible(t) and cap>1:
            await asyncio.sleep(15)
            if not g.halt:t=await episode(c,g,1,1,cap=cap)
        model=c["model"]
        failed=bool(t["error"] and (recoverable(t["error"]) or t["error"] in ('http_400','http_403','http_404')))
        recent[model]=(recent.get(model,0)+1) if failed else 0
        if recent[model]>=3 and c["batch"]!="ZH-POS":paused.add(model)
        n+=1
        if t["error"] or n%8==0:print(now(),c["batch"],model,c["id"],t['stop'],t['error'],n,len(g.ledger.ids),t.get('location',''),flush=True)
        if "location" in t and not g.halt:raise RuntimeError("Inspect isolated controller error")
    try:
        checks=lines(HERE/'controls.jsonl')
        for j,c in enumerate(checks):
            v=existing(c,g)
            if v=='isolated':print('isolated',c['id'],flush=True)
            if type(v) is int and not g.halt:
                reserve=sum(2 for x in checks[j+1:] if type(existing(x,g)) is int)
                cap=min(TURNS,PRE_LIMIT-g.ledger.pre-reserve+v,LIMIT-len(g.ledger.ids)+v)
                if cap>v:await take(c,v,cap)
        # A failed approval control is evidence, never an exclusion criterion.
        recent.clear()
        paused.clear()
        # Reserve worst-case headroom before admitting each complete block. Two independent sessions at most.
        for group in groups.values():
            pending=[]
            for c in group:
                v=existing(c,g)
                if v=="isolated":print("isolated",c["id"],flush=True)
                if type(v) is int and c['model'] not in paused:pending.append((c,v))
            if g.halt:break
            if not pending:continue
            if len(g.ledger.ids)+TURNS*len(pending)>LIMIT:break
            q=asyncio.Queue()
            for pair in pending:q.put_nowait(pair)
            async def worker():
                while not q.empty() and not g.halt:
                    c,v=q.get_nowait()
                    await take(c,v)
            await asyncio.gather(worker(),worker())
        print('finished',n,'requests',len(g.ledger.ids),'paused',sorted(paused),flush=True)
    finally:await g.http.aclose()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=['run','resume'])
    p.add_argument('--allow-real',action='store_true')
    opt=p.parse_args()
    if not opt.allow_real:p.error("Real inference requires --allow-real")
    with lock():
        if opt.action=='run' and (HERE/'commands.jsonl').exists():p.error('Use resume for a previous run')
        append(HERE/'commands.jsonl',dict(start=now(),action=opt.action))
        asyncio.run(work(lines(HERE/'cases.jsonl'),opt.allow_real))
