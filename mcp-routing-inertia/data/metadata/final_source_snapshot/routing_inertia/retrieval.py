import hashlib
import json
import logging
import re
import time
from array import array
from functools import lru_cache
import numpy as np
from rank_bm25 import BM25Okapi
from .common import ROOT, RAW, load, dump

INSTRUCTION='Represent this sentence for searching relevant passages: '

def tokenize(s):
    s=re.sub(r'([a-z])([A-Z])',r'\1 \2',s)
    return re.findall(r'[a-z0-9]+',s.lower())

def tool_text(schema,view='full'):
    name=schema['name']; description=schema.get('description') or ''; params=schema.get('inputSchema',{})
    if view=='name': return name
    if view=='name_schema': return name+'\n'+json.dumps(params,ensure_ascii=False)
    if view=='name_description': return name+'\n'+description
    if view=='original': return json.dumps(schema,ensure_ascii=False)
    if view=='normalized': return json.dumps({'name':name,'description':description,'inputSchema':params},ensure_ascii=False,sort_keys=True,separators=(',',':'))
    if view=='full': return name+'\n'+description+'\n'+json.dumps(params,ensure_ascii=False)
    raise ValueError(view)

def order(scores): return np.argsort(-np.asarray(scores),kind='stable')
def ranks(scores):
    o=order(scores); r=np.empty(len(o),dtype=int); r[o]=np.arange(1,len(o)+1); return r
def rrf(score_arrays,k=60,weights=None):
    if weights is None: weights=[1]*len(score_arrays)
    return sum(w/(k+ranks(s)) for w,s in zip(weights,score_arrays))

class Dense:
    def __init__(self,config):
        if config.get('model','BAAI/bge-small-en-v1.5')!='BAAI/bge-small-en-v1.5':
            raise ValueError('This implementation supports BAAI/bge-small-en-v1.5 only; a different configured model is never silently substituted.')
        if not 1<=config.get('max_length',512)<=512:
            raise ValueError('Pinned BGE-small max_length must be between 1 and 512; history caps cannot extend model context.')
        import torch
        from transformers import AutoTokenizer,AutoModel
        self.torch=torch; self.config=config
        model_dir=ROOT/'.cache/bge-small-en-v1.5'; model_dir.mkdir(parents=True,exist_ok=True)
        import shutil
        for p in RAW.glob('bge__*'): shutil.copyfile(p,model_dir/p.name.removeprefix('bge__'))
        self.tokenizer=AutoTokenizer.from_pretrained(model_dir,local_files_only=True,trust_remote_code=False)
        self.model=AutoModel.from_pretrained(model_dir,local_files_only=True,trust_remote_code=False,use_safetensors=True)
        self.device=config.get('device','cpu')
        if self.device=='cuda' and not torch.cuda.is_available(): raise RuntimeError('Configured CUDA unavailable; record error and choose a new explicit CPU condition')
        torch.set_num_threads(4); self.model.to(self.device).eval()
        self.max_length=config.get('max_length',512); self.cache={}
        self.cache_dir=ROOT/'.cache/embeddings'; self.cache_dir.mkdir(parents=True,exist_ok=True)
        self.cache_file=self.cache_dir/('bge-small-fp32'+config.get('cache_namespace','')+'.npz')
        if self.cache_file.exists():
            z=np.load(self.cache_file,allow_pickle=False); self.cache=dict(zip(z['keys'].tolist(),z['vectors']))
        logging.info('Dense loaded device=%s cached_vectors=%s',self.device,len(self.cache))

    def key(self,text):
        return hashlib.sha256((load(RAW/'bge_info.json')['sha']+'|CLS|L2|'+str(self.max_length)+'|'+text).encode()).hexdigest()

    def encode(self,texts):
        keys=[self.key(t) for t in texts]
        missing={k:t for k,t in zip(keys,texts) if k not in self.cache}
        items=list(missing.items()); batch=self.config.get('batch_size',32)
        for start in range(0,len(items),batch):
            part=items[start:start+batch]
            tokens=self.tokenizer([t for k,t in part],padding=True,truncation=True,max_length=self.max_length,return_tensors='pt').to(self.device)
            with self.torch.inference_mode():
                v=self.model(**tokens).last_hidden_state[:,0]
                v=self.torch.nn.functional.normalize(v,p=2,dim=1).cpu().numpy()
            self.cache.update(zip([k for k,t in part],v))
            if start%1024==0: logging.info('Embedding %s/%s',min(start+batch,len(items)),len(items))
        return np.stack([self.cache[k] for k in keys]) if keys else np.zeros((0,384),dtype=np.float32)

    def save(self):
        if self.cache: np.savez(self.cache_file,keys=np.asarray(list(self.cache)),vectors=np.stack(list(self.cache.values())))

    def query(self,texts): return self.encode([INSTRUCTION+t for t in texts])

class Library:
    def __init__(self,ids,texts,dense,config):
        self.ids=list(ids); self.texts=texts; self.dense=dense; self.config=config
        bm=config.get('bm25',{})
        self.bm25=BM25Okapi([tokenize(t) for t in texts],k1=bm.get('k1',1.5),b=bm.get('b',.75),epsilon=bm.get('epsilon',.25))
        self.embeddings=dense.encode(texts)
    def score(self,text,vector):
        return self.bm25.get_scores(tokenize(text)),self.embeddings@vector

def history_text(history,condition):
    if condition=='H0' or not history: return ''
    selected=history[-1:] if condition in ['H1','H2','H3'] else history[-2:] if condition=='H6' else history
    if condition in ['H1','H4']:
        return '\n'.join(c['name'] for b in selected for c in b['calls'])
    out=[]; seen=set()
    for b in selected:
        for c in b['calls']:
            # Identity ablation touches explicit name fields only. Preserve arguments/observations verbatim.
            item={}
            if condition!='no_names' and not (condition=='dedup_names' and c['name'] in seen): item['name']=c['name']
            seen.add(c['name']); item['arguments']=c['arguments']
            if condition!='H2': item['observation']=c['observation']
            out.append(json.dumps(item,ensure_ascii=False,separators=(',',':')))
    return '\n'.join(out)

@lru_cache(maxsize=32)
def token_ids(tokenizer,text):
    # Compact cache is a performance optimization only. Preserve all original token IDs.
    return array('I',tokenizer.encode(text,add_special_tokens=False))

def prepare_input(user,history,tokenizer,max_length,history_cap):
    """Reserve original user tokens before history; most recent suffix of history retained."""
    q=token_ids(tokenizer,user); h=token_ids(tokenizer,history)
    instruction_n=len(token_ids(tokenizer,INSTRUCTION))
    budget=max_length-instruction_n-5
    retained_q=q[:budget]
    allowed=max(0,min(history_cap,budget-len(retained_q)))
    retained_h=h[-allowed:] if allowed else []
    # Preserve untouched strings when no truncation is needed; decoding is only applied at a token boundary.
    qt=user if len(q)<=budget else tokenizer.decode(list(retained_q),skip_special_tokens=True)
    ht=history if len(h)<=allowed else tokenizer.decode(list(retained_h),skip_special_tokens=True)
    text=qt+('\nHistory:\n'+ht if ht else '')
    # A literal separator can tokenize slightly differently; explicit audit of actual model input below.
    actual=len(tokenizer.encode(INSTRUCTION+text,add_special_tokens=True))
    while actual>max_length and retained_h:
        retained_h=retained_h[:-1]; ht=tokenizer.decode(list(retained_h),skip_special_tokens=True)
        text=qt+('\nHistory:\n'+ht if ht else '')
        actual=len(tokenizer.encode(INSTRUCTION+text,add_special_tokens=True))
    return text,ht,dict(user_chars=len(user),history_chars=len(history),user_tokens=len(q),history_tokens=len(h),user_truncated=len(q)>budget,history_truncated=len(retained_h)<len(h),retained_history_tokens=len(retained_h),input_chars=len(text),input_tokens=actual,actual_model_truncated=actual>max_length)
