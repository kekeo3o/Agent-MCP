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
        self.http=httpx.AsyncClient(transport=transport or httpx.AsyncHTTPTransport(retries=0,trust_env=False),
              headers={'Authorization':'Bearer '+self.secret} if self.secret else {},
              follow_redirects=False,trust_env=False,timeout=httpx.Timeout(320,connect=35),limits=httpx.Limits(max_connections=4))
        self.sema=asyncio.Semaphore(CONCURRENCY)
        self.capacity=CONCURRENCY
        self.healthy=0
        self.delay=0
        self.serial=asyncio.Lock()
        self.cool=0
        self.rate_limited=False
        self.halt=False
    async def ask(self,rid,kind,q):
        async with self.sema:
            if self.rate_limited:
                async with self.serial:return await self._send(rid,kind,q)
            return await self._send(rid,kind,q)
    async def _send(self,rid,kind,q):
        if self.cool>time.monotonic():await asyncio.sleep(self.cool-time.monotonic())
        if self.halt:raise RuntimeError("account_unavailable")
        assert not self.secret or self.secret not in encode(q)
        self.ledger.reserve(rid,kind,q)
        a=dict(rid=rid,time=now(),request=json.loads(encode(q)))
        start=time.monotonic()
        try:
            r=await self.http.post(BASE+'/chat/completions',json=q)
            a['status']=r.status_code
            if r.status_code!=200:
                a['error']='http_'+str(r.status_code)
                if r.status_code in (401,402):self.halt=True
                if r.status_code==429:
                    self.rate_limited=True
                    self.cool=time.monotonic()+30
                elif r.status_code>=500:self.cool=time.monotonic()+8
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
        if a.get('error'):
            self.healthy=self.delay=0
        elif self.capacity<4 and not self.rate_limited and kind!='pre':
            self.healthy+=1
            self.delay+=a['seconds']
            if self.healthy>=96 and self.delay/self.healthy>2:
                self.sema.release()
                self.capacity+=1
                self.healthy=self.delay=0
                a["capacity_after"]=self.capacity
        freeze(self.root/'requests' /(rid+'.json'),a)
        self.ledger.finish(a)
        return a

def recoverable(error):
    return error in {'http_408','http_429','http_502','http_503','http_504','http_500','ConnectTimeout','ReadTimeout',
                     'ConnectError','ReadError','RemoteProtocolError','WriteTimeout','PoolTimeout'}
