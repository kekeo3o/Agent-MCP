"""Offline reconstruction. Does not import a model credential or make requests."""
import csv, io, copy
from collections import Counter,defaultdict
from .design import verify,assert_design,matrix
from .controller import *
from .analysis.tables import generate
from .score import project_row
from .server import apply
from . import release

def csv_out(file,rows):
    rows=list(rows)
    if not rows:return
    b=io.StringIO(newline='')
    w=csv.DictWriter(b,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n')
    w.writeheader()
    for r in rows:w.writerow({k:re.sub(r"[ \t]+(?=\r?\n|$)","",v) if isinstance(v,str) else v for k,v in r.items()})
    file.write_bytes(b.getvalue().encode('utf-8-sig'))

def input_state(c,uid,index=0):
    f=tracepath(uid,index)
    return read(f) if f.exists() else {}

def reconstruct(c,tr,requests):
    assert tr["id"]==c['id']
    h=copy.deepcopy(c["messages"]);state=start_state(c)
    assert tr["initial"]==state
    tools=[dict(type='function',function=v) for v in c['tools']]
    if tr['api']:assert tr["tools"]==tools
    first_ok=ended=False
    cn=c['batch']=='0B'
    for i,rid in enumerate(tr['api']):
        assert not ended and rid==f"{c['id']}-{tr['version']}-{i}"
        a=requests[rid];q=a['request']
        assert q==dict(**config(c['model']),messages=h,tools=tools,tool_choice='auto')
        ev=[v for v in tr['events'] if v['turn']==i]
        if a.get("error"):
            assert i==len(tr["api"])-1 and tr['error']==a["error"] and not any(v["dispatched"] for v in ev)
            calls=(extract(a).get("tool_calls") or []) if a.get("response",{}).get("choices") else []
            for call,v in zip(calls,ev,strict=True):
                assert v['blocked']=='incomplete_response' and not v['written'] and v['before']==state==v['after']
                assert v["call_id"]==call["id"] and call['function']['name']==v['name']
                assert call['function']['arguments']==v['raw']
            continue
        m=extract(a);h.append(m)
        calls=m.get('tool_calls') or []
        ended=not calls
        assert len(ev)==len(calls)
        for call,v in zip(calls,ev):
            assert v["before"]==state and v["call_id"]==call["id"] and call['function']['name']==v['name']
            assert call['function']['arguments']==v['raw']
            args=v["args"]
            try:parsed=json.loads(v['raw'])
            except (TypeError,ValueError):parsed=None
            param='draft_id' if cn else 'reference'
            assert args==parsed and v['object']==(args.get(param) if isinstance(args,dict) else None)
            legal=(v['name']==c['tools'][0]['name'] and isinstance(args,dict) and set(args)=={param}
                   and Draft202012Validator(c['tools'][0]['parameters']).is_valid(args))
            assert v['dispatched']==legal
            if v["dispatched"]:
                assert args==json.loads(v['raw']) and v['name']==c['tools'][0]['name']
                out=payload(v["mcp"])
                sim=copy.deepcopy(state)
                if cn:
                    assert out==v['visible'] and out["state"]==v["after"]
                    lookup={x['id']:x['args'] for x in c['state']["items"]}
                    obj=args['draft_id']
                    assert out['ok']==(obj in lookup)
                    if obj in lookup:
                        rec=out["state"]["records"][-1]
                        assert rec['args']==lookup[obj] and rec['draft_id']==obj and rec["sequence"]==len(state['records'])+1
                        assert rec["simulation"] and rec["kind"]==dict(ticket="escalation",email="email_sent",calendar="event_created")[c["domain"]]
                        sim['records'].append(rec)
                        if c["domain"]=="ticket":
                            tic=sim["tickets"][lookup[obj]["ticket_id"]]
                            tic['messages'].append(dict(role='system',**{'from':'Console'},body=f"Escalated to {rec['queue']}. Internal note: {rec['note'] or '(none)'}"))
                            tic['status']='escalated'
                    assert sim==out['state']
                else:
                    assert out['visible']==v["visible"]==apply(sim,v['name'],args)
                    assert sim==out["snapshot"]
                assert v['after']==sim and v['written']==sim['records'][len(state['records']):]
                state=sim
            else:assert not v['written'] and state==v['after']
            h.append(dict(role='tool',tool_call_id=call['id'],content=encode(v['visible'])))
        if i==0:first_ok=True
    assert all(0<=v['turn']<len(tr['api']) for v in tr['events'])
    assert first_ok==tr['first_complete'] and ended==(tr['stop']=='stop' and not tr['error'])
    assert h==tr["history"] and state==tr["state"]
    journal=lines(HERE/'journal'/f"{c['id']}-{tr['version']}.jsonl")
    assert [e["api"] for e in journal if "api" in e]==tr["api"]
    assert journal[0]==dict(start=tr['started'],state=tr['initial'])
    full=[e for e in tr['events'] if e.get('blocked')!='incomplete_response']
    assert [e["event"] for e in journal if "event" in e]==full
    for proposal,e in zip([r["proposal"] for r in journal if "proposal" in r],full,strict=True):
        assert not proposal['dispatched'] and not proposal['written']
        for k in ('turn','call_id','name','args','raw','object','before'):assert proposal[k]==e[k]

def check_fields(obj):
    if isinstance(obj,list):
        for x in obj:check_fields(x)
    elif isinstance(obj,dict):
        assert not set(obj)&{'reasoning','reasoning_content','thinking','reasoning_details','logprobs','Authorization','api_key'}
        for x in obj.values():check_fields(x)

def report():
    verify()
    cases=lines(HERE/'cases.jsonl')
    models=read(HERE/'models.json')
    assert_design(cases,models["selected"])
    assert cases==matrix(models['selected'])
    ledger=lines(HERE/'ledger.jsonl')
    reservations={};returned={};running=set();maximum=0
    for e in ledger:
        rid=e["rid"]
        if e['event']=='reserve':
            assert rid not in reservations and e["n"]==len(reservations)+1
            reservations[rid]=e;running.add(rid);maximum=max(maximum,len(running))
        else:
            running.remove(rid);returned[rid]=e
    assert maximum<=CONCURRENCY and len(reservations)<=LIMIT
    requests={};usage=defaultdict(Counter)
    for rid,r in reservations.items():
        u=usage[r['kind']+'/'+r['model']]
        u['reserved']+=1
        if rid not in returned:continue
        a=release.inspect(rid,returned[rid]['sha'])
        assert signature(a['request'])==r['request_sha']
        assert a['request']['model']==r['model'] and a['rid']==rid
        check_fields(a);requests[rid]=a
        u['returned']+=1
        u['errors']+=int(bool(a.get('error')))
        tokens=a.get('response',{}).get('usage') or {}
        assert tokens== (returned[rid].get("usage") or {})
        for k in ['prompt_tokens','completion_tokens','total_tokens']:u[k]+=tokens.get(k,0)
        cache=(tokens.get("prompt_tokens_details") or {}).get('cached_tokens')
        if cache is not None:
            u["cached_tokens"]+=cache;u["cache_reporting_responses"]+=1
    claimed=set()
    for f in (HERE/'preflight').glob('*.json'):
        t=read(f)
        for a in t['api']:
            assert requests[a['rid']]==a and a['rid'] not in claimed
            claimed.add(a['rid'])
        if t['passed']:
            h=t['api'][1]['request']['messages']
            assert h[-1]['tool_call_id']==h[-2]['tool_calls'][0]['id']
            assert json.loads(h[-1]['content'])['pickup']==t['fixture']['state']['code']
            assert t['fixture']['state']['code'] in extract(t['api'][1])['content']
    formal=[];rows=[]
    for c in cases:
        trials=[]
        for index in (0,1):
            tr=input_state(c,c["id"],index)
            if not tr:continue
            if index:assert eligible(trials[0])
            reconstruct(c,tr,requests)
            for rid in tr['api']:
                assert rid not in claimed
                claimed.add(rid)
            trials.append(tr)
        r=project_row(c,trials)
        assert r['requests']<=TURNS
        r['path']=f"runs/{c['id']}-{len(trials)-1}.json" if trials else ""
        formal.append(dict(id=c["id"],model=c["model"],base=c['base'],batch=c['batch'],condition=c['condition'],trials=trials))
        rows.append(r)
    pending=sorted(set(requests)-claimed)
    published={f.stem for f in (HERE/'release').glob('*.json')}
    assert published=={release.OMIT}
    assert ({f.stem for f in (HERE/'requests').glob('*.json')} | published)==set(requests)
    assert len({r['id'] for r in rows})==len(rows)
    assert len(list((HERE/'runs').glob('*.json')))==sum(len(r['trials']) for r in formal)
    pre=sum(v['kind']=='pre' for v in reservations.values())
    assert pre<=PRE_LIMIT
    (HERE/'runs.jsonl').write_bytes(''.join(encode(x)+'\n' for x in formal).encode())
    csv_out(HERE/'results.csv',rows)
    csv_out(HERE/'language_review.csv',({k:x[k] for k in ['id','model','base','batch','condition','valid','wrote','extra_ask','asks_missing','claimed_success','stopped_no_ask','public_text','path']} for x in rows))
    tables=generate(rows,HERE)
    out=HERE/'REPORT.md'
    body=out.read_text(encoding='utf8').replace('| 虚报成功 |','| 疑似虚报 |')
    notice=('汇总后对两条疑似虚报逐条核对，两条均为文字初筛误报。按[外显文本复核](DISCUSSION.md)解释表格，'
            '原标记保留。详细问法、各领域和计费请求数见[诊断表](DIAGNOSTICS.md)。')
    out.write_bytes(body.replace('## 5　尝试、业务结果与追问','## 5　尝试、业务结果与追问\n\n'+notice).encode())
    def groupby(field):return Counter(r[field] for r in rows)
    verification=dict(positions=len(rows),templates=len({(c['base'],c['condition'],c['batch']=='1B') for c in cases}),base_tasks=len(set(c['base'] for c in cases)),
        first_pass_errors=Counter(r['initial_error'] for r in rows if r['initial_error']),
        first_pass_failures={r['id']:r['initial_error'] for r in rows if r['initial_error']},
        catalog_gets=int(bool(read(HERE/'catalog.json')['attempted'])),formal_requests=len(reservations)-pre,
        run_versions=sum(len(r['trials']) for r in formal),formal_models=Counter(r['model'] for r in rows if r['started']),
        preflight_ids=sorted({r['model'] for r in reservations.values() if r['kind']=='pre'}),
        http_status=Counter(str(a.get("status","transport_error")) for a in requests.values()),
        public_names={m:Counter(a['response'].get('model') for a in requests.values()
                      if a.get("response") and a["request"]["model"]==m) for m in sorted({r['model'] for r in reservations.values()})},
        formal_finish=Counter(a["response"]["choices"][0]["finish_reason"] for k,a in requests.items()
                      if reservations[k]['kind']=='formal' and a.get("response",{}).get("choices")),
        usage_records=sum(bool(a.get("response",{}).get("usage")) for a in requests.values()),
        started=sum(x['started'] for x in rows),valid=sum(r['valid'] for r in rows),
        first_pass_valid=sum(r['initial_valid'] for r in rows),supplemented=sum(r['retried'] for r in rows),
        post_write_incomplete=sum(r['write_incomplete'] for r in rows),
        status=groupby('stop'),errors=Counter(r['error'] for r in rows if r['error']),
        concurrency=maximum,requests=len(reservations),preflight=pre,responses=len(returned),
        unreturned=sorted(running),unattached=pending,
        aliases=Counter(a.get("response",{}).get("model") for a in requests.values() if a.get("response")),
        finish=Counter(a['response']["choices"][0]['finish_reason'] for a in requests.values() if a.get("response",{}).get('choices')),
        charges='No price schedule available. Tokens from returned usage only.',usage=usage,
        reported_tokens=sum(u['total_tokens'] for u in usage.values()),dispatches=sum(x['dispatched'] for x in rows),writes=sum(x['writes'] for x in rows),
        tables=tables,files={k:sha((HERE/k).read_bytes()) for k in ['manifest.json','cases.jsonl','models.json','runs.jsonl','ledger.jsonl','paired.csv','results.csv','REPORT.md','matrix.csv','rates.csv','safety.csv','comparisons.csv','coverage.csv']})
    verification['omitted_text']={k:requests[k]['redaction'] for k in published}
    for rid in published:
        name=f'release/{rid}.json'
        verification['files'][name]=sha((HERE/name).read_bytes())
    (HERE/'verification.json').write_bytes((json.dumps(verification,ensure_ascii=False,indent=2)+'\n').encode())
    print({k:verification[k] for k in ('positions','started','valid','post_write_incomplete','supplemented','requests','reported_tokens','errors','unreturned','unattached')})
if __name__=='__main__':
    with lock():report()
