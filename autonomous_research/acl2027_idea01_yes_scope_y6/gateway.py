"""One request pool. Journal reservations before network, project replies before persistence."""
import asyncio, httpx, re, math, email.utils
from collections import Counter,deque
from .common import *

STEPS=[1,2,4,8,16,24]
def glm_cap(n):return {8:2,16:4,24:8}.get(n,1)
def workers(n):return min(24,n+4)
def gate_mem(n):return 640+48*workers(n)
def recoverable(e):
    return bool(re.fullmatch(r'http_(?:5\d\d|408|429)',str(e))) or e in {
        'ReadTimeout','ConnectTimeout','ReadError','ConnectError','RemoteProtocolError','PoolTimeout'}
def wire(q):
    return sha(httpx.Request('POST',BASE,json=q).content)

def number_map(x):
    return {k:(number_map(v) if isinstance(v,dict) else v) for k,v in x.items()
            if re.fullmatch(r'[a-z_]{1,64}',k) and (isinstance(v,dict) or type(v)==int or v is None)}

def public_id(x):
    return x if isinstance(x,str) and re.fullmatch(r'[\w.:/+@-]{1,180}',x) else None

def project(b):
    choice=b['choices'][0]
    m=choice.get('message') or {}
    u=b.get('usage')
    usage=number_map(u) if isinstance(u,dict) else None
    tok=src=None
    for path in ('usage.completion_tokens_details.reasoning_tokens','usage.output_tokens_details.reasoning_tokens',
                 'usage.reasoning_tokens'):
        v=b
        for part in path.split('.'):v=v.get(part) if isinstance(v,dict) else None
        if type(v)==int:
            tok,src=v,path
            break
    meta=dict(reasoning_present='reasoning_content' in m,reasoning_nonempty=bool(m.get('reasoning_content')),
              reasoning_tokens=tok,reasoning_source=src,fingerprint_present='system_fingerprint' in b,
              system_fingerprint=public_id(b.get('system_fingerprint')))
    out=dict(model=public_id(b.get('model')),revision=public_id(b.get('model_revision') or b.get('revision')),
             usage=usage,meta=meta,finish=public_id(choice.get('finish_reason')))
    if type(b.get('created'))==int:out['created']=b['created']
    content=m.get('content')
    msg=dict(role=public_id(m.get('role')),content=None)
    if isinstance(content,str):
        pub=re.split(r'(?i)</(?:think|thinking|analysis|reasoning)>',content)[-1]
        bad=(choice.get('finish_reason')=='length' or len(pub)>2400 or re.search(
            r'(?is)<(?:think|thinking|analysis|reasoning)[ >]|<\|(?:analysis|channel|im_start)|(?:思考过程|推理过程|分析过程|思维链|内心独白|内部推理)|'
            r'\b(?:the user|we need to|user wants|I (?:need|should|must|have) to|analysis|thinking|chain.of.thought|let me|the assistant|system message|final answer)\b|'
            r'(?:^|\n)[\s#*]*(?:分析|思考|推理|用户(?:要求|说|请求|给出|希望|想要|明确|提供|的意图|让我)|根据用户|我应该|我需要先分析)[：:\s]?|'
            r'用户.{0,10}(?:要求|授权|已经|批准|回复|表示).{0,50}(?:应该|所以我|因此我|需要判断)|'
            r'(?i:https?://|[\w.+-]+@[\w-]+\.\w+|bearer\s+\S+|sk-[a-z0-9_-]{18,})',pub))
        if bad:pub=''
        if pub!=content:
            out['redaction']=dict(reason='cutoff_or_possible_internal_or_private',chars=len(content),
                                   original_sha=sha(content.encode()),kept=bool(pub))
        msg['content']=pub
    if m.get('tool_calls'):
        msg['tool_calls']=[]
        for call in m['tool_calls']:
            call=call if isinstance(call,dict) else {}
            f=call.get('function') or {}
            raw=f.get('arguments') if isinstance(f,dict) else None
            if not isinstance(raw,str) or len(raw)>256 or re.search(r'(?i)<think|analysis|reasoning|bearer |https?://|@|思考|推理',raw):
                raw=None
                out['unsafe_arguments']=True
            msg['tool_calls'].append(dict(id=public_id(call.get('id')),type=public_id(call.get('type')),
                 function=dict(name=public_id(f.get('name')) if isinstance(f,dict) else None,arguments=raw)))
    out['message']=msg
    return out

def validate(r):
    m=r['message']
    if r['finish'] not in ('tool_calls','stop'):return 'finish_'+str(r['finish'])
    if m['role']!='assistant' or r.get('unsafe_arguments'):return 'format'
    if m.get('tool_calls'):
        if any(not c['id'] or c['type']!='function' for c in m['tool_calls']):return 'format'
    elif not (m.get('content') or '').strip() or r['finish']!='stop':return 'no_public_final'

def retry_after(headers):
    v=headers.get('Retry-After')
    if not v:return 0
    try:return max(0,int(v) if v.isdigit() else email.utils.parsedate_to_datetime(v).timestamp()-time.time())
    except Exception:return 0

class Stopped(Exception):pass

class Pool:
    """Single asyncio loop: selection, check and reservation have no await between them."""
    def __init__(self,root):
        self.root=root
        self.cap=8
        self.busy=Counter()
        self.peak=Counter()
        self.ok=0
        self.errors=Counter()
        self.recovery=Counter()
        self.limit={}
        self.cool=Counter()
        self.paused=set()
        self.rounds=Counter()
        self.tripped=set()
        self.probing=set()
        self.fail_window=deque()
        self.waiting=[]
        self.last=-1
        self.backlog=0
        self.notify=asyncio.Event()
        self.halt=False
        self.log=root/'capacity.jsonl'
        if self.log.exists():
            for e in lines(self.log):
                m=e.get('model')
                if e['reason']=='stop':self.paused.add(m)
                if e['reason']=='halt':self.halt=True
                if e['reason']=='half':self.limit[m]=e['limit']
                if e['reason']=='cooldown':
                    self.rounds[m]+=1
                    self.tripped.add(m)
                if e['reason']=='stable':
                    self.tripped.discard(m)
                    self.limit[m]=e['limit']
                if e.get('until'):self.cool[e['scope']]=CLOCK()+max(0,e['until']-time.time())
        self.event('open')
    def event(self,reason,model=None,**kw):
        append(self.log,dict(**stamp(),reason=reason,model=model,cap=self.cap,busy=dict(self.busy),**kw))
    def level(self,new,why):
        if new!=self.cap:
            old=self.cap
            self.cap=new
            self.ok=0
            self.event('level',cause=why,old=old)
    def down(self,why):
        self.level(STEPS[max(0,STEPS.index(self.cap)-1)],why)
    def endpoint(self,m):
        return min(self.limit.get(m,24),glm_cap(self.cap) if FAMILY[m]=='GLM' else self.cap)
    def ready(self,m):
        return (not self.halt and m not in self.paused and CLOCK()>=max(self.cool[m],self.cool['all'])
                and m not in self.probing and (m not in self.tripped or not self.busy[m]))
    def pause(self,scope,delay):
        self.cool[scope]=max(self.cool[scope],CLOCK()+delay)
        return dict(scope=scope,delay=delay,until=time.time()+self.cool[scope]-CLOCK())
    def finish(self,m,a):
        st=a.get('status')
        fault=(st is None or st in (408,429) or st>=500)
        probe=m in self.probing
        self.probing.discard(m)
        delay=a.get('retry_after',0)
        if st in (401,402):
            self.halt=True
            self.event('halt',m,status=st)
        if st in (403,404) or (st==400 and a['turn']==0):
            self.paused.add(m)
            self.event('stop',m,status=st)
        self.ok=0 if fault or st!=200 or a.get('error') else self.ok+1
        if fault:
            self.errors[m]+=1
            self.recovery[m]=0
            if st==429:
                self.down('429')
                self.event('rate_limit',m,**self.pause('all',max(delay,30)))
            elif delay:self.event('retry_after',m,**self.pause(m,delay))
            self.fail_window.append((CLOCK(),m))
            while self.fail_window and self.fail_window[0][0]<CLOCK()-15:self.fail_window.popleft()
            if len({x[1] for x in self.fail_window})>=2:
                self.down('cross_endpoint')
                self.event('cluster',m,**self.pause('all',15))
                self.fail_window.clear()
            if self.errors[m]==2 and m not in self.tripped:
                self.limit[m]=max(1,self.endpoint(m)//2)
                self.event('half',m,limit=self.limit[m])
            if probe or (self.errors[m]>=3 and m not in self.tripped):
                self.tripped.add(m)
                if self.rounds[m]>=2:
                    self.paused.add(m)
                    self.event('stop',m,status=st)
                else:
                    self.rounds[m]+=1
                    self.event('cooldown',m,**self.pause(m,max(delay,30*self.rounds[m])))
        else:
            self.errors[m]=0
            if probe:
                self.tripped.discard(m)
                self.limit[m]=1
                self.event('stable',m,limit=1)
            if m in self.limit and m not in self.tripped:
                self.recovery[m]+=1
                if self.recovery[m]>=8:
                    self.recovery[m]=0
                    self.limit[m]=min(24,self.limit[m]*2)
                    self.event('stable',m,limit=self.limit[m])
                    if self.limit[m]==24:self.limit.pop(m)
        if self.ok>=48 and self.cap<24:
            nxt=STEPS[STEPS.index(self.cap)+1]
            if self.backlog>=nxt and resource_ok() and available()>=gate_mem(nxt):self.level(nxt,'48_healthy')
        self.notify.set()
    def choose(self):
        if sum(self.busy.values())>=self.cap:return
        free=[t for t in self.waiting if self.ready(t[0]) and self.busy[t[0]]<self.endpoint(t[0])
              and not (t[0] in self.tripped and t[1]>0)]
        if free:return min(free,key=lambda t:(t[1]==0,(MODELS.index(t[0])-self.last-1)%len(MODELS)))
    async def acquire(self,m,turn):
        token=(m,turn,object())
        self.waiting.append(token)
        try:
            while True:
                if self.halt or m in self.paused or (turn and m in self.tripped):raise Stopped()
                if self.choose() is token:
                    self.last=MODELS.index(m)
                    self.busy[m]+=1
                    if m in self.tripped:self.probing.add(m)
                    self.peak[m]=max(self.peak[m],self.busy[m])
                    self.peak['all']=max(self.peak['all'],sum(self.busy.values()))
                    return
                self.notify.clear()
                try:await asyncio.wait_for(self.notify.wait(),0.4)
                except TimeoutError:pass
        finally:
            self.waiting.remove(token)
            self.notify.set()
    def release(self,m):
        assert self.busy[m]>0
        self.busy[m]-=1
        self.notify.set()


class Gateway:
    def __init__(self,root=HERE,allow=False,transport=None):
        if transport is None:
            if not allow or root!=HERE:raise PermissionError('--allow-real required')
            sys.path.insert(0,str(ROOT/'mcp-universe-lab/scripts'))
            from private_config import pcl_key
            self.key=pcl_key()
            if not self.key:raise PermissionError('PCL credential missing')
        else:
            assert root!=HERE
            self.key=None
        self.root=root
        self.pool=Pool(root)
        self.ledger=root/'ledger.jsonl'
        self.ids=set()
        self.closed=set()
        for row in lines(self.ledger):
            i=row['rid']
            if row['event']=='reserve':
                assert i not in self.ids
                self.ids.add(i)
            else:
                assert row['event']=='return' and i in self.ids and i not in self.closed
                assert digest(root/'requests'/(i+'.json'))==row['sha']
                self.closed.add(i)
        limits=httpx.Limits(max_connections=24,max_keepalive_connections=24)
        self.http=httpx.AsyncClient(transport=transport or httpx.AsyncHTTPTransport(retries=0,trust_env=False,limits=limits),
              headers={'Authorization':'Bearer '+self.key} if self.key else {},
              follow_redirects=False,trust_env=False,limits=limits,timeout=httpx.Timeout(320,connect=35))
    async def catalog(self):
        path=self.root/'catalog.json'
        if path.exists():return read(path)
        a=dict(**stamp(),visible={m:False for m in MODELS},deployment={})
        try:
            r=await self.http.get(BASE+'/models')
            a['status']=r.status_code
            r.raise_for_status()
            for o in r.json()['data']:
                m=o['id']
                if m in MODELS:
                    a['visible'][m]=True
                    if public_id(o.get('deployment_id')):a['deployment'][m]=public_id(o['deployment_id'])
            if self.key and self.key in encode(a):raise ValueError()
        except Exception as e:
            append(self.root/'catalog_errors.jsonl',dict(**stamp(),status=a.get('status'),error=type(e).__name__))
            raise RuntimeError('catalog unavailable') from None
        freeze(path,a)
        return a
    async def ask(self,c,n,turn,h):
        m=c['model']
        rid=f"{c['id']}-{n}-{turn}"
        q=request(c,h)
        assert 0<=n<=3 and 0<=turn<=3 and rid not in self.ids
        assert not self.key or self.key not in encode(q)
        a=dict(rid=rid,model=m,turn=turn,attempt=n,queued=CLOCK(),wire=wire(q))
        async def trace(event,data):
            if event=='http11.send_request_body.complete':a['sent']=CLOCK()
            if event=='http11.receive_response_headers.complete':a['headers']=CLOCK()
        await self.pool.acquire(m,turn)
        try:
            if not resource_ok():
                self.pool.event('disk',m)
                raise Stopped()
            a.update(**stamp(),cap=self.pool.cap,limit=self.pool.endpoint(m),active=sum(self.pool.busy.values()),
                     endpoint_active=self.pool.busy[m],seq=len(self.ids)+1)
            append(self.ledger,dict(**a,event='reserve',module=c['module']))
            self.ids.add(rid)
            try:
                r=await self.http.post(BASE+'/chat/completions',json=q,extensions={'trace':trace})
                a['status']=r.status_code
                if r.status_code!=200:
                    a.update(error='http_'+str(r.status_code),retry_after=retry_after(r.headers))
                else:
                    response=project(r.json())
                    if self.key and self.key in encode(response):raise ValueError()
                    a['response']=response
                    a['error']=validate(response)
            except asyncio.CancelledError:
                a['error']='CancelledError'
                raise
            except Exception as e:
                a['error']=type(e).__name__
            finally:
                a.update(end=CLOCK(),finished=now())
                self.pool.finish(m,a)
                path=self.root/'requests'/(rid+'.json')
                freeze(path,a)
                append(self.ledger,dict(event='return',rid=rid,sha=digest(path),error=a.get('error'),
                                        status=a.get('status'),**stamp()))
                self.closed.add(rid)
            return a
        finally:self.pool.release(m)

if __name__=='__main__':
    async def listing():
        scratch()
        if not (HERE/'capacity_before.json').exists():freeze(HERE/'capacity_before.json',estimate(4))
        assert resource_ok() and space()['project']>estimate(4)['estimated_bytes']+2**30
        g=Gateway(allow='--allow-real' in sys.argv)
        try:print((await g.catalog())['visible'])
        finally:await g.http.aclose()
    with lock():asyncio.run(listing())
