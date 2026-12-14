"""Budget each source field ONCE; factorial deletion never reallocates content."""
from array import array
from functools import lru_cache
import json
import re
from tokenizers import Tokenizer
from ..common import RAW
from ..retrieval import INSTRUCTION
from .core import key

FACTORS=['F000','F100','F010','F001','F110','F101','F011','F111']
class Tokens:
    def __init__(self,path=None):
        self.t=Tokenizer.from_file(str(path or RAW/'bge__tokenizer.json')); self.t.no_truncation()
    @lru_cache(maxsize=192)
    def ids(self,text): return array('I',self.t.encode(text,add_special_tokens=False).ids)
    def n(self,text,special=False): return len(self.t.encode(text,add_special_tokens=special).ids)
    def decode(self,ids): return self.t.decode(list(ids),skip_special_tokens=True)
    def clip(self,text,budget):
        ids=self.ids(text)
        if len(ids)<=budget: return text
        if budget<=0: return ''
        n=max(0,budget-3)
        while n:
            h=(n+1)//2; tail=n//2
            out=self.decode(ids[:h])+' … '+(self.decode(ids[-tail:]) if tail else '')
            if self.n(out)<=budget: return out
            n-=1
        return self.decode(ids[:1]) if budget else ''
    def filler(self,budget):
        # Diagnostic placeholder, not claimed semantically neutral in every model.
        text=' '.join(['placeholder']*(budget+3)); ids=self.ids(text)
        text=self.decode(ids[:budget])
        while self.n(text)>budget: text=self.decode(self.ids(text)[:-1])
        return text

def raw_records(history):
    return [dict(round=i,call=j,I=c['name'],A=json.dumps(c['arguments'],ensure_ascii=False,separators=(',',':')),O=json.dumps(c['observation'],ensure_ascii=False,separators=(',',':'))) for i,b in enumerate(history) for j,c in enumerate(b['calls'])]

def field_value(records,field,budget,tok,structured=False):
    if not records or budget<=0: return '',[]
    if field=='I' and not structured:
        kept=[]; text=''
        for r in reversed(records):
            proposed=r['I']+('\n'+text if text else '')
            if tok.n(proposed)<=budget: text=proposed; kept.append(r['round'])
        return text,sorted(set(kept))
    chosen=list(records)
    def wrap(r,value): return json.dumps({'step':r['round'],'call':r['call'],'value':value},ensure_ascii=False,separators=(',',':')) if structured else f"[{r['round']}.{r['call']}] "+value
    while len(chosen)>1 and tok.n('\n'.join(wrap(r,'x') for r in chosen))>budget: chosen=chosen[1:]
    n=len(chosen); overhead=tok.n('\n'.join(wrap(r,'') for r in chosen)); available=max(0,budget-overhead-n)
    alloc=[available//n+int(i>=n-available%n) for i in range(n)]
    def build():
        pairs=[(r,tok.clip(r[field],k)) for r,k in zip(chosen,alloc) if k>0]
        return '\n'.join(wrap(r,v) for r,v in pairs if v),[r['round'] for r,v in pairs if v]
    text,kept=build()
    while tok.n(text)>budget and max(alloc,default=0)>0:
        i=max(range(n),key=lambda j:alloc[j]); alloc[i]-=1; text,kept=build()
    return text,sorted(set(kept))

def components(history,budgets,tok,structured=False,offset=0):
    records=raw_records(history)
    for r in records: r['round']+=offset
    values={}; audits=[]
    for field in 'IAO':
        value,kept=field_value(records,field,budgets[field],tok,structured)
        original='\n'.join(r[field] for r in records)
        values[field]=value
        complete=all(r['round'] in kept and (r[field] in value or json.dumps(r[field],ensure_ascii=False)[1:-1] in value) for r in records)
        audits.append(dict(field=field,raw_tokens=tok.n(original),retained_tokens=tok.n(value),budget=budgets[field],retained_rounds=kept,source_rounds=len(history),truncated=not complete,content_hash=key(value)))
    return values,audits

def render(query,values,condition,tok=None,matched=False):
    sections=[]
    for bit,field in zip(condition[1:],'IAO'):
        value=values[field] if bit=='1' else (tok.filler(tok.n(values[field])) if matched else '')
        if value: sections.append({'I':'Tool identity','A':'Past arguments','O':'Past observations'}[field]+':\n'+value)
    return query+('\n\n'+'\n\n'.join(sections) if sections else '')

def residuals(text,tool_names):
    exact=sum(text.count(n) for n in tool_names)
    suffixes={n.split('_',1)[-1] for n in tool_names}
    return dict(exact_tool_name_mentions=exact,ambiguous_function_suffix_mentions=sum(text.count(n) for n in suffixes))

def normalize(name): return re.sub(r'[^A-Za-z0-9]+',' ',re.sub(r'([a-z])([A-Z])',r'\1 \2',name)).lower().strip()
