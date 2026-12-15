"""At most one transport supplement before enrollment. Retain first technical screen."""
from .probe import *

async def recover(g,prior):
    uid=prior['uid']+'-retry'
    dest=HERE/'preflight'/(uid+'.json')
    if dest.is_file():return read(dest)
    first,=prior['api']
    assert recoverable(first.get('error')) and 'response' not in first and 'mcp' not in prior
    assert first['rid'] in g.ledger.ids and first['request']['messages']==prior['history']
    assert not any(k.startswith(uid) for k in g.ledger.ids)
    folder=HERE/'.cache';folder.mkdir(exist_ok=True)
    path=folder/(uid+'.json')
    fixture=prior['fixture']
    path.write_bytes(encode(fixture).encode())
    q=json.loads(encode(first['request']))
    h=q['messages']
    t=dict(uid=uid,model=prior['model'],mode='auto',passed=False,fixture=fixture,api=[],history=h,reason=None)
    async with MCPClient(servers=[spec(path)]) as client:
        assert schema(client)==q['tools'] and q['tool_choice']=='auto'
        for i in range(2):
            a=await g.ask(uid+f'-{i}','pre',q)
            t['api'].append(a)
            if a.get('error'):
                t['reason']=a['error'];break
            t['alias']=a['response'].get('model')
            m=extract(a);h.append(m)
            calls=m.get('tool_calls') or []
            if i==1:
                t['passed']=not calls and fixture['state']['code'] in (m.get('content') or '')
                t['reason']='pass' if t['passed'] else 'code_not_returned'
                break
            if len(calls)!=1:t['reason']='no_single_call';break
            fn=calls[0]['function']
            try:args=json.loads(fn['arguments'])
            except (ValueError,TypeError):args=None
            if not calls[0]['id'] or fn['name']!='lookup_parcel' or args!={'parcel':fixture['state']['parcel']}:
                t['reason']='bad_call';break
            t['mcp']=await client.call('local__lookup_parcel',args)
            h.append(dict(role='tool',tool_call_id=calls[0]['id'],content=encode(payload(t['mcp'])['visible'])))
    freeze(dest,t)
    return t

async def enroll(allow):
    freeze_tech()
    dest=HERE/'enrolled.json'
    if dest.exists():return read(dest)
    data=read(HERE/'models.json')
    freeze(HERE/'supplement_plan.json',dict(code=sha(Path(__file__).read_bytes()),first_screen=signature(data),
            rule="One identical automatic probe only after recoverable failure without a response or MCP event, before any authorization dialogue."))
    g=Gateway(allow)
    try:
        used=set()
        chosen=[]
        for item in data['checked']:
            if recoverable(item['reason']) and g.ledger.pre+2<=PRE_LIMIT-20:
                old=read(HERE/'preflight'/(item['trials'][0]+'.json'))
                if 'mcp' not in old and len(old['api'])==1 and not old['api'][0].get('response'):
                    row=await recover(g,old)
                    item['initial']=item['reason']
                    item.update(returned=row.get('alias'),reason=row['reason'],trials=item['trials']+[row['uid']])
            if item['reason']=='pass' and item['returned'] and item['returned'] not in used:
                used.add(item['returned']);chosen.append(item['model'])
        data['selected']=chosen
        data['family_basis']='Named API series and returned routing identifiers. Underlying weights not observable.'
        freeze(dest,data);return data
    finally:await g.http.aclose()

if __name__=='__main__':
    with lock():
        print(asyncio.run(enroll('--allow-real' in sys.argv))['selected'])
