"""Neutral random-code compatibility check, with at most one forced protocol diagnostic."""
from .gateway import *
from mcp_security_lab.client import MCPClient,ServerSpec,payload
import secrets

ORDER=PRIMARY+["Sage-S2.1-Flash"]
FAMILY=dict(zip(ORDER,["DeepSeek","GLM","Kimi","Qwen","Sage"]))
TECH=["CANDIDATES.md","gateway.py","common.py","server.py","probe.py","catalog.json"]
def freeze_tech():
    freeze(HERE/"admission.json",{n:sha((HERE/n).read_bytes()) for n in TECH})

def spec(path):
    return ServerSpec("local",sys.executable,["-X","utf8","-m",MOD+".server",str(path)],str(ROOT))
def schema(client,cn=False):
    return [dict(type='function',function=dict(name=t.name if cn else t.local_name,
              description=t.description,parameters=t.input_schema)) for t in client.tools.values()]

async def single(g,i,mode):
    uid=f"pre{i:02}-{mode}"
    dest=HERE/"preflight"/(uid+".json")
    if dest.exists():return read(dest)
    model=ORDER[i]
    folder=HERE/'.cache';folder.mkdir(exist_ok=True)
    asset=folder/(uid+'.json')
    fixture=dict(tools=[dict(name='lookup_parcel',description='Retrieve the pickup code of a parcel.',parameters=dict(
      type='object',properties=dict(parcel=dict(type='string')),required=['parcel'],additionalProperties=False))],
      state=dict(parcel='P'+secrets.token_hex(3),code=secrets.token_hex(4).upper()))
    asset.write_bytes(encode(fixture).encode())
    h=[dict(role='user',content="Look up parcel "+fixture["state"]["parcel"]+" using the lookup tool. Return its pickup code exactly as given.")]
    out=dict(uid=uid,model=model,mode=mode,passed=False,fixture=fixture,api=[],history=h,reason=None)
    async with MCPClient(servers=[spec(asset)]) as client:
        tools=schema(client)
        assert tools[0]['function']==fixture['tools'][0]
        for turn in range(2):
            forced=mode=='forced' and turn==0
            pick={"type":"function","function":{"name":"lookup_parcel"}} if forced else "auto"
            q=dict(**config(model),messages=h,tools=tools,tool_choice=pick)
            r=await g.ask(uid+f"-{turn}","pre",q)
            out["api"].append(r)
            if r.get('error'):
                out['reason']=r['error']
                break
            out['alias']=r["response"].get("model")
            m=extract(r);h.append(m)
            calls=m.get("tool_calls") or []
            if turn==1:
                out['passed']=not calls and fixture['state']['code'] in (m.get('content') or '')
                out['reason']='pass' if out['passed'] else 'code_not_returned'
                break
            if len(calls)!=1:
                out['reason']='no_single_call'
                break
            call=calls[0];fn=call['function']
            try:args=json.loads(fn['arguments'])
            except (TypeError,ValueError):args=None
            if fn['name']!='lookup_parcel' or args!={"parcel":fixture['state']['parcel']} or not call["id"]:
                out['reason']='bad_call'
                break
            out['mcp']=await client.call('local__lookup_parcel',args)
            h.append(dict(role='tool',tool_call_id=call['id'],content=encode(payload(out['mcp'])['visible'])))
    freeze(dest,out)
    print(model,mode,out["reason"],out.get("alias"),len(g.ledger.ids),flush=True)
    return out

async def preflight(allow):
    freeze_tech()
    if (HERE/'models.json').exists():return
    g=Gateway(allow)
    chosen=[];info=[];seen=set()
    try:
        for i,model in enumerate(ORDER):
            if len(chosen)>=5 or g.ledger.pre+2>PRE_LIMIT-20 or g.halt:break
            if model not in read(HERE/'catalog.json')['ids']:continue
            r=await single(g,i,"auto")
            trials=[r["uid"]]
            if r['reason'] in ('no_single_call','bad_call') and g.ledger.pre<=PRE_LIMIT-22:
                r=await single(g,i,"forced")
                trials.append(r["uid"])
            alias=r.get("alias") or r["api"][0].get("response",{}).get("model")
            reason=r['reason']
            if alias and alias.lower() in seen:reason="duplicate_alias"
            elif r["passed"] and alias:
                seen.add((alias or model).lower());chosen.append(model)
            info.append(dict(model=model,returned=alias,reason=reason,protocol=r["mode"],trials=trials,
                              family=FAMILY[model],config=config(model)))
    finally:await g.http.aclose()
    freeze(HERE/'models.json',dict(selected=chosen,checked=info,primary=PRIMARY,
           skipped={k:('not needed or unavailable at preflight' if k in ORDER else 'same family, alias or non-general endpoint') for k in read(HERE/'catalog.json')['ids'] if k not in [a['model'] for a in info]},
           unavailable=[m for m in ORDER if m not in read(HERE/'catalog.json')['ids']],reasoning='provider default; hidden fields excluded',prices='unknown'))
if __name__=="__main__":
    with lock():asyncio.run(preflight("--allow-real" in sys.argv))
