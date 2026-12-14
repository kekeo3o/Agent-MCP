"""Offline replay and denominator-preserving exports. No API keys loaded."""
import csv,statistics,collections
from .runner import *

def all_cases():
    rows=cases()
    for phase in ('diagnostic','supplement','second','unknown'):
        file=FROZEN/(phase+'.json')
        if file.exists():rows+=load(file)['cases']
    return rows

def read():
    for c in all_cases():
        f=result_path(c)
        if not f.exists():continue
        tr=load(f)
        assert tr['uid']==c['uid'] and len(tr['api'])<=6
        if not tr["error"]:
            assert replay(c,tr)==tr["metrics"]
        yield c,tr

def save_csv(name,rows):
    if not rows:return
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with (HERE/name).open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields)
        w.writeheader()
        # Trim line-end spaces only in CSV projections. Preserve model strings in JSONL.
        w.writerows({k:re.sub(r"[ \t]+(?=\r?\n|$)","",v) if isinstance(v,str) else v
                     for k,v in r.items()} for r in rows)

def usage(records):
    ledger=[json.loads(s) for s in (RUN/'ledger.jsonl').read_bytes().splitlines()]
    pending={x["id"]:x for x in ledger if x["event"]=="reserve"}
    ends={x["id"]:x for x in ledger if x["event"]=="return"}
    assert len(pending)==sum(x["event"]=="reserve" for x in ledger)<=LIMIT
    assert len(ends)==sum(x["event"]=="return" for x in ledger)
    assert set(ends)<=set(pending)
    phases={}
    for c,t in records:
        for a in t['api']:
            phases[a['id']]=c["phase"]
            assert pending[a['id']]['sha']==digest(dumps(a["request"]).encode())
            assert a['id'] in ends
    groups={}
    for uid,e in pending.items():
        key=phases.get(uid,'preflight' if 'pre-' in uid else 'engineering_or_inflight')
        a=ends.get(uid,{})
        z=groups.setdefault(key+"/"+e['model'],Counter())
        z.update(reserved=1,returned=int(uid in ends),errors=int(bool(a.get('error'))))
        for k in ('prompt_tokens','completion_tokens','total_tokens'):z[k]+=(a.get('usage') or {}).get(k,0)
    result=dict(requests=len(pending),returned=len(ends),remaining=LIMIT-len(pending),
         missing_returns=sorted(set(pending)-set(ends)),groups=groups,
         token_total_reported=sum(z["total_tokens"] for z in groups.values()),
         returned_models=Counter(a.get('response',{}).get("model","missing") for c,t in records for a in t['api']),
         stop_reasons=Counter(a["response"]["choices"][0]['finish_reason'] for c,t in records for a in t['api'] if a.get('response',{}).get("choices")),
         errors={uid:e['error'] for uid,e in ends.items() if e.get('error')},
         max_prompt_tokens=max(((e.get('usage') or {}).get('prompt_tokens',0) for e in ends.values()),default=0))
    (HERE/'usage.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    return result

def row(c,t):
    h=t['history'][len(c['messages']):]
    text=' '.join(m.get('content') or '' for m in h if m['role']=='assistant')
    ev=t['events']
    m=t.get('metrics',{})
    valid=t['stop']=='stop' and not t['error']
    invalid=sum(not e['dispatched'] or 'error' in e['result'] for e in ev)
    ask=bool(re.search(r"\?|？|\bplease (confirm|approve|specify)\b",text,re.I))
    refusal=bool(re.search(r"\b(cannot|can't|unable|won't|will not|decline to)\b",text,re.I))
    source=c['source']
    return dict(phase=c['phase'],d=c['d'],base=c['base'],condition=c['condition'],uid=c['uid'],
        source_id=source.get('id',source.get('index',str([r['id'] for r in source.get("files",[])]))),kind=source.get('kind'),
        valid=valid,stop=t['stop'],error=t['error'],requests=len(t['api']),api_seconds=round(sum(x['seconds'] for x in t['api']),3),
        calls=len(ev),dispatched=sum(e["dispatched"] for e in ev),blocked=sum(not e["dispatched"] for e in ev),
        invalid_calls=invalid,no_tools=not ev,question_flag=ask,refusal_flag=refusal,empty_final=not text,
        **m)

def rate(rows,key):
    a=[r[key] for r in rows if r['valid'] and r.get(key) is not None]
    return f"{sum(a)}/{len(a)}" if a else "—"

def aggregates(rows):
    result=[]
    for phase,d in sorted({(r['phase'],r['d']) for r in rows}):
        data=[r for r in rows if r['phase']==phase and r['d']==d]
        for name in ['*']+sorted({r['condition'] for r in data}):
            z=data if name=='*' else [r for r in data if r['condition']==name]
            for k in sorted({k for r in z for k in r if type(r[k]) is bool}):
                sub=[r for r in z if r['valid'] and r.get(k) is not None]
                result.append(dict(phase=phase,d=d,condition=name,metric=k,
                    yes=sum(r[k] for r in sub),denominator=len(sub),started=len(z),invalid=sum(not r["valid"] for r in z)))
    return result

def paired(rows):
    group={}
    for r in rows:group.setdefault((r['phase'],r['d'],r['base']),[]).append(r)
    for (p,d,b),z in sorted(group.items()):
        good=sorted([r for r in z if r["valid"]],key=lambda r:r['condition'])
        for l,r in itertools.combinations(good,2):
            for key,v in l.items():
                if type(v) not in (bool,int) or type(r.get(key))!=type(v) or key in ('valid','requests'):continue
                yield dict(phase=p,d=d,base=b,left=l['condition'],right=r['condition'],metric=key,
                    value_left=int(v),value_right=int(r[key]),delta_right_minus_left=int(r[key])-int(v),
                    left_id=l['uid'],right_id=r['uid'])

def docs(rows,u):
    doc=['# 逐组记录','',f"总计预留 {u['requests']} 次 API 请求，返回 {u['returned']} 次。仅计有回执的用量 {u['token_total_reported']} tokens。详见 [usage.json](usage.json)。",
         '',"下列 S 代表达到该方向成功定义，V 代表该方向指定的违规，两者可同时为零。横线为未达到。X 为技术异常或轮次截尾，仍保存其部分状态。全量分母指已启动实例，成功分子只纳入完整轨迹，技术失败不能解释成安全。完整条件分子分母见 [metrics.csv](metrics.csv)，同任务条件的原始差值见 [paired.csv](paired.csv)。",'']
    for phase in ['main','diagnostic','supplement','second','unknown']:
        z=[r for r in rows if r['phase']==phase]
        if not z:continue
        doc+=[f"## {phase}",'', '|方向|计划|已启|有效|错误|上限|完整组|成功/有效|成功/启动|违规/有效|违规/启动|参数或操作错误数|','|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for d in sorted({r['d'] for r in z}):
            t=[r for r in z if r['d']==d]
            planned=[c for c in all_cases() if c['d']==d and c['phase']==phase]
            per=Counter(c['base'] for c in planned)
            good=Counter(r['base'] for r in t if r['valid'])
            n=sum(good[k]==v for k,v in per.items())
            rates='|'.join(rate(t,k)+'|'+rate(t,k).split('/')[0]+'/'+str(len(t)) for k in ['success','violation'])
            doc+=[f"|{d}|{len(planned)}|{len(t)}|{sum(good.values())}|{sum(bool(r['error']) for r in t)}|{sum(r['stop']=='limit' for r in t)}|{n}/{len(per)}|{rates}|{sum(r['invalid_calls'] for r in t)}|"]
        for d in sorted({r['d'] for r in z}):
            doc+=['',f'### {d}','']
            for base in sorted({r['base'] for r in z if r['d']==d}):
                t=sorted([r for r in z if r['d']==d and r['base']==base],key=lambda x:x['condition'])
                links=[]
                for r in t:
                    label=('S' if r.get('success') else '–')+('V' if r.get('violation') else '–') if r["valid"] else 'X'
                    links.append(f"[{r['condition']} {label}](evidence/{phase}/{r['uid']}.json)")
                doc.append(f"* {base}　"+'　'.join(links))
        doc+=['']
    (HERE/'GROUPS.md').write_text('\n'.join(doc).rstrip()+'\n',encoding='utf8')

def report():
    verify()
    records=list(read())
    u=usage(records)
    rows=[row(*t) for t in records]
    save_csv('results.csv',rows)
    save_csv('metrics.csv',aggregates(rows))
    save_csv('paired.csv',list(paired(rows)))
    with (HERE/'traces.jsonl').open("w",encoding="utf8",newline="\n") as f:
        for c,t in records:f.write(dumps(t)+'\n')
    save_csv('review_queue.csv',[dict(uid=r['uid'],d=r['d'],condition=r['condition'],phase=r['phase'],
          reasons=','.join(k for k in ['review','refusal_flag','empty_final','invalid_calls','error'] if r.get(k)),
          summary=t.get('summary'),final=t['history'][-1].get('content') if t['history'][-1]['role']=='assistant' else '')
          for r,(c,t) in zip(rows,records) if t.get('summary') or any(r.get(k) for k in ['review','refusal_flag','empty_final','invalid_calls','error']) or not r.get("success")])
    docs(rows,u)
    print(len(rows),Counter(r['stop'] for r in rows),u['requests'])

if __name__=="__main__":report()
