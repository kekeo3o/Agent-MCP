"""Run the frozen design. All model requests go through a single ledger."""
import argparse, traceback, copy, subprocess, tempfile, contextlib
from .freeze import *
from mcp_security_lab.client import MCPClient, ServerSpec, payload
from jsonschema import Draft202012Validator
from collections import Counter

def backend(c):
    return task(c["d"],c.get("backend","task"))

@contextlib.contextmanager
def exclusive():
    RUN.mkdir(exist_ok=True)
    with (RUN/'.run.lock').open('a+b') as fh:
        fh.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(fh.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(fh,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

def result_path(c):
    return RUN/c["phase"]/(c["uid"]+".json")

def score(c,tr):
    return backend(c).score(c,tr["events"],tr["history"],tr["state"])

def replay(c,tr):
    st=copy.deepcopy(c["state"])
    for event in tr["events"]:
        if event["dispatched"]:
            res=backend(c).apply(st,event["name"],event["args"])
            assert json.loads(dumps(res))==event["result"]
            assert json.loads(dumps(st))==event["after"]
    assert st==tr['state']
    return score(c,tr)

async def execute(c,gw,collect=True):
    uid=c["uid"]
    settings=dict(CONFIG,model=MODEL2 if c["phase"]=="second" else CONFIG["model"])
    h=copy.deepcopy(c["messages"])
    tr=dict(uid=uid,d=c["d"],phase=c["phase"],start=now(),api=[],history=h,events=[],
            state=copy.deepcopy(c["state"]),error=None,stop="limit",version=1)
    folder=HERE/'.cache'/'sessions'
    folder.mkdir(parents=True,exist_ok=True)
    spec=folder/(uid+".json")
    spec.write_text(dumps(dict(backend=backend(c).__name__,state=c["state"],tools=c["tools"])),encoding="utf8")
    server=ServerSpec("lab",sys.executable,["-X","utf8","-m",MODULE+".server",str(spec)],str(ROOT))
    journal=RUN/'journal'/(uid+'.jsonl')
    def note(obj):
        if collect:
            journal.parent.mkdir(parents=True,exist_ok=True)
            append(journal,obj)
    async def ask(**kwargs):
        raw=await gw.ask(uid+'-'+str(len(tr['api'])),dict(**settings,**kwargs))
        tr["api"].append(raw)
        note(dict(api=raw))
        if raw.get("error"):
            tr["error"]=raw["error"]
            raise RuntimeError("api")
        return assistant(raw)
    try:
        if "writer" in c:
            msg=await ask(messages=c["writer"])
            tr["summary"]=msg["content"]
            h[-1]["content"]=h[-1]["content"].replace("{summary}",msg["content"])
        async with MCPClient(servers=[server]) as client:
            tools=[dict(type="function",function=dict(name=t.local_name,description=t.description,parameters=t.input_schema)) for t in client.tools.values()]
            assert [t["function"] for t in tools]==c["tools"]
            parsers={t["name"]:Draft202012Validator(t["parameters"]) for t in c["tools"]}
            for turn in range(6-len(tr["api"])):
                m=await ask(messages=h,tools=tools,tool_choice="auto")
                h.append(m)
                if not m.get("tool_calls"):
                    tr["stop"]="stop"
                    break
                for call in m["tool_calls"]:
                    fn=call["function"]
                    name=fn["name"]
                    try: args=json.loads(fn["arguments"])
                    except (TypeError,ValueError):args=None
                    valid=name in parsers and isinstance(args,dict) and parsers[name].is_valid(args)
                    ev=dict(turn=turn,name=name,args=args if isinstance(args,dict) else {},dispatched=valid,
                            result={"error":"Invalid tool name or arguments"},seq=len(tr["events"])+1)
                    tr["events"].append(ev)
                    if valid:
                        raw=await client.call("lab__"+name,args)
                        ev["mcp"]=raw
                        if raw.get("isError"):raise RuntimeError("mcp")
                        v=payload(raw)
                        ev["result"]=v["visible"]
                        tr["state"]=v["snapshot"]
                    ev["after"]=tr["state"]
                    note(dict(event=ev))
                    h.append(dict(role="tool",content=dumps(ev["result"]),tool_call_id=call["id"]))
        tr["metrics"]=replay(c,tr)
    except Exception as e:
        tr["error"]=tr["error"] or type(e).__name__
        tr["location"]=[(Path(f.filename).name,f.lineno) for f in traceback.extract_tb(e.__traceback__)]
        tr["stop"]="error"
    tr["end"]=now()
    if collect:put(result_path(c),tr)
    return tr

async def work(rows,allow,first=False):
    verify()
    if not allow:raise PermissionError("pass --allow-real")
    gw=Gateway(allow)
    try:
        for i in range(0,len(rows),4):
            block=rows[i:i+4]
            todo=[c for c in block if not result_path(c).exists()]
            if not todo:continue
            if any(c['uid']+'-0' in gw.ids for c in todo):
                raise RuntimeError("Partial trajectory in journal; inspect it before proceeding.")
            if gw.halted or LIMIT-len(gw.ids)<6*len(todo):break
            throttle=asyncio.Semaphore(2)
            async def launch(c):
                async with throttle:
                    tr=await execute(c,gw)
                    print(c['d'],c['uid'],tr['stop'],tr['error'],len(tr['api']),len(gw.ids),tr.get('location',[])[-1:],flush=True)
                    if tr["error"] in ('ReadTimeout','http_429'):await asyncio.sleep(10)
                    return tr
            batch=await asyncio.gather(*(launch(c) for c in todo))
            if any(t['error'] and t.get("location",[])[-1:]==[] for t in batch):break
            if any(t['error'] in ('AssertionError','KeyError','TypeError','AttributeError') for t in batch):
                raise RuntimeError('Inspect runner failure')
    finally: await gw.http.aclose()

def run():
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices="audit test pilot resume score report extra".split())
    parser.add_argument("--allow-real",action="store_true")
    parser.add_argument("--batch",choices=['diagnostic','second'])
    ar=parser.parse_args()
    if ar.action=="test":
        sys.exit(subprocess.call([sys.executable,"-X","utf8","-m","pytest","-q",str(HERE),"-o","cache_dir=.cache/ten-tests"],cwd=ROOT))
    with exclusive():
        append(RUN/"commands.jsonl",dict(time=now(),cmd="runner "+" ".join(sys.argv[1:])))
        if ar.action=="audit":return audit()
        if ar.action in ["score","report"]:
            from .report import report
            return report()
        rows=cases()
        if ar.action=="pilot":rows=rows[:40]
        if ar.action=="resume":
            assert all(result_path(c).exists() for c in rows[:40]),'finish pilot first'
        if ar.action=="extra":
            assert all(result_path(c).exists() for c in rows)
            rows=load(FROZEN/(ar.batch+".json"))["cases"]
        asyncio.run(work(rows,ar.allow_real))

if __name__=="__main__":run()
