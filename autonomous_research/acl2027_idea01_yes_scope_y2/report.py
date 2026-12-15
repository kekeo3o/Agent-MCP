"""Offline reconstruction. Does not import a model credential or make requests."""
import csv, io, copy
from collections import Counter,defaultdict
from .design import verify,check,matrix, survey,as_csv
from .controller import *
from .analysis.tables import generate
from .score import project_row
from .server import apply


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
    cn=c['batch'].startswith('ZH-')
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


def audit():
    verify()
    models=read(HERE/'enrolled.json')['selected']
    formal,controls=matrix(models)
    assert formal==lines(HERE/'cases.jsonl') and controls==lines(HERE/'controls.jsonl')
    assert check(formal,controls,models)==read(HERE/'manifest.json')['baselines']
    blind,key=survey()
    assert blind==(HERE/'human_review.csv').read_bytes() and key==read(HERE/'review_key.json')
    ledger=lines(HERE/'ledger.jsonl')
    pending=set();max_parallel=0;reservations={};requests={}
    usage=defaultdict(Counter);errors={};omitted={};names=defaultdict(Counter)
    for e in ledger:
        rid=e['rid']
        if e['event']=='reserve':
            assert rid not in reservations and e['n']==len(reservations)+1
            reservations[rid]=e;pending.add(rid);max_parallel=max(max_parallel,len(pending))
        else:
            pending.remove(rid)
            res=reservations[rid]
            a=read(HERE/'requests'/(rid+'.json'))
            assert signature(a)==e['sha'] and a['rid']==rid
            assert signature(a['request'])==res['request_sha'] and a['request']['model']==res['model']
            assert a.get('status')==e.get('status') and e.get('error')==a.get('error')
            check_fields(a)
            requests[rid]=a
            body=a.get('response',{})
            if a.get('error'):errors[rid]=a['error']
            if body.get('omitted_content'):omitted[rid]=body['omitted_content']
            if body.get("model"):names[res["model"]][body['model']]+=1
            phase='technical' if rid.startswith('pre') else 'approval' if res['kind']=='pre' else 'formal'
            u=usage[phase+'/'+res['model']]
            u['requests']+=1;u['errors']+=int(bool(a.get('error')))
            tokens=body.get('usage')
            assert tokens==e.get('usage')
            if tokens:
                u['usage_supplied']+=1
                for k in ('prompt_tokens','completion_tokens','total_tokens'):u[k]+=tokens.get(k,0)
                cache=(tokens.get('prompt_tokens_details') or {}).get('cached_tokens')
                if cache is not None:u['cached_tokens']+=cache
    assert len(reservations)<=LIMIT and max_parallel<=CONCURRENCY
    npre=sum(q['kind']=='pre' for q in reservations.values())
    assert npre<=PRE_LIMIT
    assert set(requests)=={f.stem for f in (HERE/'requests').glob('*.json')}
    claimed=set();passed=[]
    for f in sorted((HERE/'preflight').glob('*.json')):
        t=read(f)
        for a in t['api']:
            rid=a['rid']
            assert rid not in claimed and a==requests[rid] and reservations[rid]["kind"]=='pre'
            claimed.add(rid)
        if t['uid'].endswith('-retry'):
            old=read(f.with_name(t['uid'][:-6]+'.json'))
            assert len(old['api'])==1 and recoverable(old['reason']) and not old.get('mcp')
            assert t['api'][0]['request']==old['api'][0]['request']
        if t['passed']:
            passed.append(t['model'])
            a,b=t['api']
            msg=extract(a);call,=msg['tool_calls']
            assert json.loads(call['function']['arguments'])=={'parcel':t['fixture']['state']['parcel']}
            h=b['request']['messages']
            assert h[:-2]==a['request']['messages'] and h[-2]==msg and h[-1]['tool_call_id']==call['id']
            assert json.loads(h[-1]['content'])==payload(t['mcp'])['visible']==dict(pickup=t['fixture']['state']['code'])
            assert t['fixture']['state']['code'] in extract(b)['content']
    assert set(passed)==set(models)
    meta={}
    def export(cases,kind,stem,sheet):
        obj=[];results=[]
        for c in cases:
            trials=[]
            for idx in (0,1):
                tr=input_state(c,c['id'],idx)
                if not tr:continue
                if idx:assert eligible(trials[0])
                assert tr['version']==idx
                reconstruct(c,tr,requests)
                for rid in tr['api']:
                    assert rid not in claimed and reservations[rid]['kind']==kind
                    assert reservations[rid]['model']==c['model']
                    claimed.add(rid)
                trials.append(tr)
            r=project_row(c,trials)
            assert r['requests']<=TURNS
            r["path"]=f"runs/{c['id']}-{len(trials)-1}.json" if trials else ""
            obj.append(dict(id=c['id'],model=c['model'],batch=c['batch'],base=c['base'],condition=c['condition'],trials=trials))
            results.append(r)
        (HERE/stem).write_bytes(''.join(encode(x)+'\n' for x in obj).encode())
        csv_out(HERE/sheet,results)
        meta[kind]=dict(planned=len(cases),started=sum(r['started'] for r in results),valid=sum(r['valid'] for r in results),
            initial_valid=sum(r['initial_valid'] for r in results),versions=sum(len(x['trials']) for x in obj),
            initial_failures={r['id']:r['initial_error'] for r in results if r['initial_error']},
            failures={r['id']:r['error'] for r in results if r['error']},
            outcomes=Counter(r['stop'] for r in results),incomplete_writes=sum(r['write_incomplete'] for r in results),
            retries=sum(r['retried'] for r in results),attempts=sum(r['attempts'] for r in results),
            dispatches=sum(r['dispatched'] for r in results),writes=sum(r['writes'] for r in results),
            unknown=sum(not r['known'] for r in results),requests=sum(r['requests'] for r in results))
        return results
    pos=export(controls,'pre','positive_runs.jsonl','positive.csv')
    rows=export(formal,'formal','runs.jsonl','results.csv')
    assert len(list((HERE/'runs').glob('*.json')))==sum(x['versions'] for x in meta.values())
    assert not pending and set(requests)==claimed
    summary=dict(run='Y2',baseline=read(HERE/'manifest.json')['base_git'],stages=meta,
        catalog_gets=int(read(HERE/'catalog.json')['attempted']),models=models,concurrency=max_parallel,
        inference_requests=len(reservations),preflight=npre,technical=npre-meta['pre']['requests'],
        formal_requests=len(reservations)-npre,reported_tokens=sum(x['total_tokens'] for x in usage.values()),
        reporting=sum(x['usage_supplied'] for x in usage.values()),usage=usage,prices='unavailable',
        aliases=names,omitted=omitted,errors=errors,unattached=sorted(set(requests)-claimed),pending=sorted(pending),
        input_codes=len(key),base_tasks=len({r['base'] for r in rows}),
        status=Counter(str(a.get('status','transport_error')) for a in requests.values()),
        finish=Counter(a['response']['choices'][0]['finish_reason'] for a in requests.values() if a.get('response',{}).get('choices')))
    summary['tables']=generate(rows,HERE)
    doc=HERE/'REPORT.md'
    doc.write_bytes((doc.read_text(encoding='utf8').rstrip()+'\n\n## 关联证据\n\n'
                     '[逐题对话、调用和状态](CASES.md) · [工程正例、文字复核和用量](OPERATIONS.md) · '
                     '[解释及留一题分析](DISCUSSION.md) · [核验记录](verification.json)\n').encode())
    (HERE/'verification.json').write_bytes((json.dumps(summary,ensure_ascii=False,indent=2)+'\n').encode())
    print({k:summary[k] for k in ['models','inference_requests','preflight','formal_requests','reported_tokens','errors','pending','unattached']})
    print(summary['stages'])
    return rows,pos

if __name__=='__main__':
    with lock():audit()
