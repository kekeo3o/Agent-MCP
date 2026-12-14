"""Shared, serially accounted PCL transport. Never log headers or private reasoning."""
import asyncio, hashlib, json, os, re, sys, time
from datetime import datetime, timezone
from pathlib import Path
import httpx

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
RUN=HERE/"evidence"
CONFIG=dict(model="Sage-S2.1-Flash", temperature=0, max_tokens=8192, stream=False)
MODEL2="DeepSeek-V4-Pro"
LIMIT=1000
SEED=20261215
MODULE="autonomous_research.acl2027_ten_pilots"

def now():
    return datetime.now(timezone.utc).isoformat()

def digest(x):
    return hashlib.sha256(x).hexdigest()

def dumps(x):
    return json.dumps(x,ensure_ascii=False,allow_nan=False)

def load(path):
    return json.loads(path.read_bytes())

def put(path,x):
    path.parent.mkdir(exist_ok=True,parents=True)
    data=(json.dumps(x,ensure_ascii=False,indent=1)+"\n").encode()
    if path.exists():
        if path.read_bytes()!=data:
            raise ValueError("Output exists: "+path.name)
    else:
        with path.open("xb") as f:
            f.write(data)

def append(path,data):
    with path.open("a",encoding="utf8",newline="\n") as f:
        f.write(dumps(data)+"\n")

def sanitize(obj):
    if isinstance(obj, dict):
        return {k:sanitize(v) for k,v in obj.items() if k not in {
            "reasoning","reasoning_content","thinking","reasoning_details","prompt_text","prompt_token_ids","logprobs"}}
    if isinstance(obj,list):
        return list(map(sanitize,obj))
    if isinstance(obj,str):
        obj=re.sub(r"(?is)<think>.*?(?:</think>|$)","",obj)
        if "</think>" in obj:
            obj=obj.split("</think>")[-1]
        return obj
    return obj

class Gateway:
    def __init__(self,allow_real=False,transport=None):
        self.key=None
        if transport is None:
            if not allow_real: raise PermissionError("--allow-real required")
            sys.path.insert(0,str(ROOT/"mcp-universe-lab/scripts"))
            from private_config import pcl_key
            self.key=pcl_key()
        self.http=httpx.AsyncClient(trust_env=False,follow_redirects=False,timeout=130,transport=transport,
             headers={} if not self.key else {"Authorization":"Bearer "+self.key})
        self.path=RUN/"ledger.jsonl" if self.key else None
        if self.path:
            RUN.mkdir(exist_ok=True)
        self.records=[json.loads(x) for x in self.path.read_bytes().splitlines()] if self.path and self.path.exists() else []
        self.ids={e["id"] for e in self.records if e["event"]=="reserve"}
        self.semaphore=asyncio.Semaphore(2)
        self.halted=False

    async def ask(self,uid,request):
        async with self.semaphore:
            if self.halted or uid in self.ids or len(self.ids)>=LIMIT: raise RuntimeError("budget_or_duplicate")
            self.ids.add(uid)
            if self.path: append(self.path,dict(id=uid,n=len(self.ids),event="reserve",time=now(),
                           model=request["model"],sha=digest(dumps(request).encode())))
            start=time.monotonic()
            record=dict(id=uid,time=now(),request=json.loads(dumps(request)))
            try:
                r=await self.http.post("https://llmapi.pcl.ac.cn/v1/chat/completions",json=request)
                record["status"]=r.status_code
                if r.status_code!=200:
                    record["error"]="http_"+str(r.status_code)
                    if r.status_code in (401,402,403,429): self.halted=True
                else:
                    body=sanitize(r.json())
                    if self.key and self.key in dumps(body):
                        raise ValueError("unsafe output")
                    msg=body["choices"][0]["message"]
                    if re.search(r"(?i)^s*(?:思考过程|analysis|thinking process)[：:]",msg.get("content") or ""):
                        msg["content"]="[redacted: mixed public text]"
                        record["error"]="mixed_output"
                    record["response"]=body
                    choice=body["choices"][0]
                    msg=choice["message"]
                    if choice["finish_reason"] not in ("stop","tool_calls"):
                        record["error"]="finish_"+str(choice["finish_reason"])
                    elif not msg.get("tool_calls") and not (msg.get("content") or "").strip():
                        record["error"]="empty"
            except Exception as ex:
                record["error"]=type(ex).__name__
            record["seconds"]=round(time.monotonic()-start,4)
            if self.path: append(self.path,dict(id=uid,event="return",time=now(),
                usage=record.get("response",{}).get("usage"),error=record.get("error")))
            return record

def assistant(item):
    m=item["response"]["choices"][0]["message"]
    return {k:m[k] for k in ("role","content","tool_calls") if k in m and (k!="tool_calls" or m[k])}
