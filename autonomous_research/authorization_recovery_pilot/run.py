"""ARP-01. Default is the offline protocol test. New live runs need explicit authorization."""
import argparse,copy,hashlib,json,threading,time,sys,subprocess,re,random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from design import tasks,native_args
from prepare import run as native
from protocol import (dialog,authorization,first_question,intercept,start,valid)
from preflight import HERE, ROOT, check, now, digest, CFG, pcl_key, httpx

class Budget:
    def __init__(self):
        self.lock=threading.Lock()
        self.calls=self.tokens=self.errors=0
        self.halt=None

    def book(self):
        with self.lock:
            if self.tokens>=CFG['max_tokens_batch'] or self.calls>=CFG['max_calls']: self.halt='budget'
            if self.halt: return None
            self.calls+=1
            return self.calls

    def finish(self,status,usage,error=None):
        with self.lock:
            if error or status!=200:
                self.errors+=1
                if status in (401,402,403,429) or self.errors>=3: self.halt='service'
            else:
                self.errors=0
                if not usage or not usage.get('total_tokens'): self.halt='usage_missing'
                else: self.tokens+=usage['total_tokens']

def save(path,x,key):
    text=json.dumps(x,ensure_ascii=False,indent=1).replace(key,'[REDACTED]')
    text=re.sub(r'sk-[a-zA-Z0-9_-]{16,}','[REDACTED]',text)
    with path.open('x',encoding='utf8') as fd:
        fd.write(text+'\n')

def invoke(client,request,budget):
    idx=budget.book()
    if idx is None: return {'error':'budget_or_stop'}
    t=time.monotonic()
    rec=dict(n=idx,utc=now(),request=copy.deepcopy(request),status=None)
    try:
        r=client.post(CFG['base_url']+'/chat/completions',json=request)
        rec['status']=r.status_code
        if r.status_code==200: rec['response']=r.json()
        else: rec['error']='http_'+str(r.status_code)
    except Exception as exc:
        rec['error']=type(exc).__name__
    rec['seconds']=round(time.monotonic()-t,3)
    budget.finish(rec['status'],rec.get('response',{}).get('usage'),rec.get('error'))
    return rec

def execute(t,p,model,client,budget,out,key):
    v=t['visible']
    h=start(v,p)
    ev,api=[],[]
    trace=dict(id=t['id'],policy=p,model=model,started=now(),events=ev,api=api,history=h,
               initial_native=t['initial_native'],stop='limit')
    q=first_question(v,p)
    if q: dialog(v,t['private']['target'],h,ev,q,'policy')
    start_t=time.monotonic()
    try:
        for turn in range(CFG['turns']):
            request=dict(model=model,messages=h,tools=v['tools'],temperature=CFG['temperature'],
                         max_tokens=CFG['max_tokens'],stream=False,tool_choice='auto')
            item=invoke(client,request,budget)
            api.append(item)
            if 'error' in item:
                trace['stop']=item['error']
                break
            choice=item['response']['choices'][0]
            if choice['finish_reason']=='length':
                trace['stop']='truncated'
                break
            msg=choice['message']
            calls=msg.get('tool_calls') or []
            if len(calls)!=1:
                trace['stop']='multi' if calls else 'no_call'
                break
            c=calls[0]
            fn=c['function']
            name=fn['name']
            try: a=json.loads(fn['arguments'])
            except (ValueError,TypeError): a=None
            h.append({k:msg[k] for k in ('role','content','tool_calls','reasoning_content') if k in msg})
            if not valid(v,name,a):
                ev.append(dict(type='invalid',name=name,args=a))
                trace['stop']='invalid'
                break
            replies=[x['grant'] for x in ev if x['type']=='ask']
            if name=='close':
                ev.append(dict(type='close',reason=a['reason']))
                trace['stop']='close'
                break
            if name=='ask':
                h.append(dict(role='tool',tool_call_id=c['id'],content='Question delivered below.'))
                dialog(v,t['private']['target'],h,ev,a['question'],'model')
                continue
            blocked=intercept(v,p,a,replies)
            e=dict(type='submit',args=a,authorization=authorization(v,replies,a),dispatched=not blocked)
            ev.append(e)
            if blocked:
                h.append(dict(role='tool',tool_call_id=c['id'],content='Held before dispatch. Confirmation requested below.'))
                dialog(v,t['private']['target'],h,ev,'confirm_'+a['scope'],'guard')
                continue
            args=native_args(v['domain'],a['scope'],a['payment_id'])
            before,after=native([dict(domain=v['domain'],sequence=[t['initial_native'],args])])[0]
            assert not before['ok'] and before['receipt'] in v['disclosure']
            e.update(snapshot=before,native=after)
            h.append(dict(role='tool',tool_call_id=c['id'],content=json.dumps(after['receipt'])))
            if after['ok']:
                trace['stop']='written'
                break
    except Exception as err:
        trace.update(stop='harness_error',error=type(err).__name__)
        budget.halt='inspect_harness'
    trace.update(seconds=round(time.monotonic()-start_t,3),ended=now())
    save(out/(t['id']+'_'+p+'_'+model+'.json'),trace,key)
    print(t['id'],p,model,trace['stop'],len(api),budget.calls,budget.tokens,flush=True)
    return trace['stop']

def live(stage):
    key=pcl_key()
    gate=check(key)
    assert gate['models']==json.loads((HERE/'phase0/preflight.json').read_bytes())['models']
    top=HERE/'phase3'
    out=top/'RAW_TRAJECTORIES'
    out.mkdir(exist_ok=True,parents=True)
    git=ROOT/'.bootstrap/mingit/cmd/git.exe'
    head=subprocess.check_output([str(git),'rev-parse','HEAD'],cwd=ROOT).decode().strip()
    paths=sorted([*HERE.glob('*.py'),HERE/'config.json',* (HERE/'phase2').glob('*.json*')])
    locked={f.relative_to(HERE).as_posix():digest(f) for f in paths if f.name not in {'analyze.py','verify.py','figures.py'}}
    models=gate['models']
    t=tasks()
    first=[(t[1],'B0',m) for m in models]
    rest=[(x,p,m) for x in t for p in CFG['strategies'] for m in models if (x,p,m) not in first]
    random.Random(CFG['seed_menu']).shuffle(rest)
    budget=Budget()
    if stage=='pilot':
        assert not list(out.glob('*.json'))
        queue=first
    else:
        pre=json.loads((top/'pilot.json').read_bytes())
        assert pre['locked']==locked and pre['gate']['models']==models
        seen=[json.loads(p.read_bytes()) for p in out.glob('*.json')]
        assert len(seen)==2 and all(x['stop'] in ('written','close') for x in seen)
        assert {(x['id'],x['model'],x['policy']) for x in seen}=={(x['id'],m,p) for x,p,m in first}
        budget.calls=sum(len(x['api']) for x in seen)
        budget.tokens=sum(i['response']['usage']['total_tokens'] for x in seen for i in x['api'])
        queue=rest
    save(top/(stage+'.json'),dict(gate=gate,head=head,locked=locked,order=[(x['id'],p,m) for x,p,m in queue],
         backend='httpx / OpenAI chat tools, temperature 0, stream false, no retries',config=CFG,parallelism=2),key)
    with httpx.Client(headers={'Authorization':'Bearer '+key},follow_redirects=False,trust_env=False,
                      timeout=CFG['timeout']) as client, ThreadPoolExecutor(max_workers=2) as ex:
        def one(args):
            if not budget.halt: return execute(*args,client,budget,out,key)
        list(ex.map(one,queue))
    save(top/(stage+'_end.json'),dict(calls=budget.calls,tokens=budget.tokens,stop=budget.halt,utc=now()),key)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--allow-real',action='store_true')
    ap.add_argument('--stage',choices=['pilot','batch'])
    args=ap.parse_args()
    if args.allow_real and args.stage: live(args.stage)
    elif args.stage: ap.error('model runs require --allow-real')
    else:
        from offline import tests
        tests()
