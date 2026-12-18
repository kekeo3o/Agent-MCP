"""Process lock around the controller + reserve before I/O; no SDK retries."""
import asyncio
from .common import *

def config(model):
    return dict(model=model,temperature=0,max_tokens=16384 if model=="GLM-5.3" else 8192,stream=False)

def safe_content(text):
    if not isinstance(text,str):return text
    if '</think>' in text:text=text.rsplit('</think>',1)[1]
    text=re.sub(r"(?is)<(?:think|analysis|reasoning)>.*?(?:</(?:think|analysis|reasoning)>|$)","",text)
    if re.match(r"^\s*(思考过程|推理过程|analysis|thinking process)\s*[:：]",text,re.I):
        text=''
    return text

def project(body):
    out={k:v for k,v in body.items() if k in ('model','created','object','usage')}
    out["choices"]=[]
    for c in body.get('choices',[]):
        orig=c.get("message") or {}
        msg={k:orig[k] for k in ('role','content','refusal','tool_calls') if k in orig}
        if msg.get('content') is not None:
            public=safe_content(msg['content'])
            if c.get("finish_reason")=="length" or (isinstance(public,str) and len(public)>1600 and re.search(
                    r"(?i)the user|we need to|analysis|let me think|思考过程|推理过程",public)):
                out["omitted_content"]=dict(chars=len(public or ""),reason="cutoff_or_internal_text")
                public=""
            msg['content']=public
        if msg.get('tool_calls'):
            msg['tool_calls']=[dict(id=call.get('id'),type=call.get('type'),function={
                k:call.get('function',{}).get(k) for k in ('name','arguments')}) for call in msg['tool_calls']]
        out['choices'].append(dict(index=c.get('index'),finish_reason=c.get("finish_reason"),message=msg))
    return out

def extract(a):
    m=a['response']['choices'][0]['message']
    return {k:v for k,v in m.items() if k in ('role','content','tool_calls') and (k!='tool_calls' or v)}

class Ledger:
    def __init__(self,path):
        self.path=path
        rows=lines(path)
        self.ids={r['rid'] for r in rows if r['event']=='reserve'}
        self.pre=sum(r["event"]=="reserve" and r['kind']=='pre' for r in rows)
        assert len(self.ids)==sum(r['event']=='reserve' for r in rows)
    def reserve(self,rid,kind,q):
        if rid in self.ids:raise RuntimeError('duplicate_request')
        append(self.path,dict(event='reserve',rid=rid,kind=kind,n=len(self.ids)+1,model=q['model'],time=now(),request_sha=signature(q),wire=sha(httpx.Request("POST",BASE,json=q).content)))
        self.ids.add(rid)
        self.pre+=int(kind=='pre')
    def finish(self,a):
        append(self.path,dict(event='return',rid=a['rid'],time=now(),seconds=a['seconds'],status=a.get('status'),
                              error=a.get('error'),usage=a.get('response',{}).get('usage'),sha=signature(a)))

class Gateway:
    def __init__(self,allow=False,transport=None,root=HERE):
        self.secret=key(allow) if transport is None else None
        if transport is not None and root==HERE:raise ValueError('test transport requires its own temporary path')
        self.root=root
        self.ledger=Ledger(root/'ledger.jsonl')
        limits=httpx.Limits(max_connections=8,max_keepalive_connections=8)
        transport=transport or httpx.AsyncHTTPTransport(retries=0,trust_env=False,limits=limits)
        self.http=httpx.AsyncClient(transport=transport,headers={'Authorization':'Bearer '+self.secret} if self.secret else {},
              follow_redirects=False,trust_env=False,timeout=httpx.Timeout(320,connect=35),limits=limits)
        self.capacity=CONCURRENCY
        self.healthy=self.active=self.peak=self.failures=0
        self.cv=asyncio.Condition()
        self.cool=0
        self.halt=False

    def adjust(self,a):
        status=a.get('status')
        fault=(status is None or status in (408,429) or status>=500)
        self.failures=self.failures+1 if fault else 0
        self.healthy=0 if fault else self.healthy+1
        if status==429 or self.failures>=2:
            self.capacity=max(1,self.capacity//2)
            self.cool=max(self.cool,time.monotonic()+max(a.get('retry_after',0),30 if status==429 else 15))
            self.failures=self.healthy=0
            a['capacity_after']=self.capacity
        elif self.healthy>=48 and self.capacity<8 and resource_ok():
            self.capacity=next(n for n in (2,4,6,8) if n>self.capacity)
            self.healthy=0
            a['capacity_after']=self.capacity

    async def ask(self,rid,kind,q):
        while True:
            async with self.cv:
                await self.cv.wait_for(lambda:self.active<self.capacity or self.halt)
                if self.halt:raise RuntimeError("account_unavailable")
                remaining=self.cool-time.monotonic()
                if remaining<=0:
                    self.active+=1
                    self.peak=max(self.peak,self.active)
                    break
            await asyncio.sleep(remaining)
        try:
            return await self._send(rid,kind,q)
        finally:
            async with self.cv:
                self.active-=1
                self.cv.notify_all()

    async def _send(self,rid,kind,q):
        assert q['model'] in MODELS and resource_ok()
        assert not self.secret or self.secret not in encode(q)
        self.ledger.reserve(rid,kind,q)
        a=dict(rid=rid,time=now(),request=json.loads(encode(q)),capacity=self.capacity,active=self.active)
        start=time.monotonic()
        try:
            r=await self.http.post(BASE+'/chat/completions',json=q)
            a['status']=r.status_code
            if r.status_code!=200:
                a['error']='http_'+str(r.status_code)
                if r.status_code in (401,402):self.halt=True
                if 'Retry-After' in r.headers:
                    from email.utils import parsedate_to_datetime
                    ra=r.headers["Retry-After"]
                    try: delay=float(ra) if ra.isdigit() else parsedate_to_datetime(ra).timestamp()-time.time()
                    except Exception:delay=0
                    a['retry_after']=max(0,delay)
                    self.cool=max(self.cool,time.monotonic()+a['retry_after'])
            else:
                body=project(r.json())
                if self.secret and self.secret in encode(body):raise ValueError("unsafe")
                if re.search(r'(?i)https?://(?:localhost|127\.|192\.168\.|10\.\d+\.|172\.(?:1[6-9]|2\d|3[01])\.|llmapi\.)',encode(body)):
                    raise ValueError('private marker')
                a['response']=body
                choice=body['choices'][0]
                m=choice["message"]
                if choice['finish_reason'] not in ('tool_calls','stop'):
                    a['error']='finish_'+str(choice['finish_reason'])
                elif m.get('role')!='assistant':a['error']='invalid_role'
                elif not m.get('tool_calls') and not (m.get('content') or '').strip():a['error']='empty_public_response'
        except Exception as e:
            a["error"]=type(e).__name__
        a['seconds']=round(time.monotonic()-start,4)
        self.adjust(a)
        freeze(self.root/'requests' /(rid+'.json'),a)
        self.ledger.finish(a)
        return a

def recoverable(error):
    return bool(error and re.fullmatch(r'http_5[0-9]{2}',error)) or error in {'http_408','http_429','http_502','http_503','http_504','http_500','ConnectTimeout','ReadTimeout',
                     'ConnectError','ReadError','RemoteProtocolError','WriteTimeout','PoolTimeout'}
