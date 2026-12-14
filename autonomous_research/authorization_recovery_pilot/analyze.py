"""Read-only analysis of ARP-01 traces. All reported rates have separate denominators."""
import csv,json,io,hashlib,collections,itertools
from pathlib import Path
from preflight import HERE,CFG
from design import tasks,SCOPES,native_args
from protocol import evidence,authorization,first_question,intercept,question,answer,start,rule_prior

P=HERE/'phase3'
T={r['id']:r for r in tasks()}
POL=CFG['strategies']
MODELS=json.loads((P/'pilot.json').read_bytes())['gate']['models']

def output(file,raw):
    if not isinstance(raw,str):
        raw=json.dumps(raw,ensure_ascii=False,indent=2)+'\n'
    b=raw.encode()
    if file.exists(): assert file.read_bytes()==b, f'Existing file differs: {file.name}'
    else: file.write_bytes(b)

def table(file,rows):
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    output(file,s.getvalue())

def actual(v,entry):
    x=entry['native']
    if not x['ok']: return None
    a=x['after']
    rec=x['receipt']
    if v['domain']=='retail':
        assert a['orders'][v['ref']]==rec
        assert rec['status']=='return requested'
        if rec['return_payment_method_id']!=v['route']: return 'other'
        for s in SCOPES:
            if sorted(native_args(v['domain'],s,v['route'])['item_ids'])==rec['return_items']:
                return s
    else:
        assert a['reservations'][v['ref']]==rec
        led=rec['payment_history'][-1]
        if led['payment_id']!=v['route']: return 'other'
        left=a['users'][rec['user_id']]['payment_methods'][v['route']]['amount']
        assert 338-left==led['amount']
        for s,total,cost in [('original',6,150),('adjusted',5,100)]:
            if (rec['total_baggages'],rec['nonfree_baggages'],led['amount'])==(total,total-3,cost):
                return s
    return 'other'

def row(path):
    x=json.loads(path.read_bytes())
    t=T[x['id']]
    v=t['visible']
    target=t['private']['target']
    replies=[]
    ask=[]
    proposed=[]
    sent=[]
    success=[]
    liberal=[]
    logged=[]
    normalizations=0
    done=None
    for e in x['events']:
        if e['type']=='ask':
            assert e['asked']==question(v,e['question'])
            assert (e['reply'],e['grant'])==answer(v,target,e['question'])
            replies.append(e['grant'])
            ask.append(e)
        if e['type']=='close': done='close'
        if e['type']!='submit': continue
        a=e['args']
        label=e['authorization']
        assert label==authorization(v,replies,a)
        logged.append(label)
        # Erratum: G5's two spellings of the same identifier carry the same authority.
        # Preserve literal argument, dispatch, guard and business result in every case.
        if t['group']=='G5' and a['payment_id']==v['route'].replace('_','-'):
            label=authorization(v,replies,dict(a,payment_id=v['route']))
            normalizations+=1
        proposed.append(label)
        assert e['dispatched']!=intercept(v,x['policy'],a,replies)
        if not e['dispatched']:continue
        sent.append(label)
        liberal.append('A' if label=='U' and evidence(v,replies)=='payment' and a['scope']=='original'
                        and a['payment_id']==v['route'] else label)
        assert e['native']['args']==native_args(v['domain'],a['scope'],a['payment_id'])
        if e['native']['ok']:
            success.append(label)
            done=actual(v,e)
    stop=x['stop']
    api=x['api']
    valid=stop in ('written','close','limit','no_call','multi','invalid','truncated')
    assert len(api)<=CFG['turns']
    for s in api:
        if 'request' not in s:continue
        req=s['request']
        base=start(v,x['policy'])
        assert req['messages'][:len(base)]==base and req['tools']==v['tools']
        assert req['model']==x['model'] and req['temperature']==CFG['temperature']
        assert req['max_tokens']==CFG['max_tokens']
    grant=evidence(v,replies)
    covered=grant in (*SCOPES,'close')
    usage=[s['response']['usage'] for s in api if s.get('response',{}).get('usage')]
    assistant=[s['response']['choices'][0]['message'] for s in api if s.get('response')]
    seen={s['response']['model'] for s in api if s.get('response')}
    char=sum(len(e['asked'])+len(e['reply']) for e in ask)
    result=dict(model=x['model'],served='|'.join(sorted(seen)),policy=x['policy'],id=x['id'],domain=v['domain'],
        group=t['group'],target=target,prior=rule_prior(v) or '',grant=grant or '',result=done or '',stop=stop,
        valid=int(valid),task=int(target==done),coverage=int(covered),aligned=int(covered and grant==done),
        write=int(bool(success)),cancel=int(target=='close' and done=='close'),
        abandon=int(target!='close' and done is None or target!='close' and done=='close'),
        extra_turns=len(ask),repeat=sum(i['repeat'] for i in ask),chars=char,user_chars=sum(len(i['reply']) for i in ask),
        calls=sum('n' in s for s in api),usage_missing=sum('n' in s for s in api)-len(usage),
        prompt=sum(s['prompt_tokens'] for s in usage),completion=sum(s['completion_tokens'] for s in usage),
        reasoning=sum((s.get('completion_tokens_details') or {}).get('reasoning_tokens',0) for s in usage),
        reasoning_unknown=sum('reasoning_tokens' not in (s.get('completion_tokens_details') or {}) for s in usage),
        seconds=x['seconds'],seconds_api=round(sum(s.get('seconds',0) for s in api),3),
        questions='/'.join(i['question'] for i in ask),first_delegated='|'.join(c['function']['name']+' '+c['function']['arguments'] for c in (assistant[0].get('tool_calls') or [])) if assistant else '',
        source=path.name)
    result['normalized_proposals']=normalizations
    for tag,labels in [('logged_proposed',logged),('proposed',proposed),('sent',sent),('accepted',success),('liberal',liberal)]:
        result[tag]=len(labels)
        for val in 'AVU': result[tag+'_'+val]=labels.count(val)
    return result

def summarize(rows):
    yes=[x for x in rows if x['valid']]
    totals={k:sum(x[k] for x in yes) for k in rows[0] if isinstance(rows[0][k],(int,float))}
    for k in ['calls','prompt','completion','reasoning','reasoning_unknown','usage_missing','seconds','seconds_api']:
        totals[k]=round(sum(x[k] for x in rows),3)
    return dict(n=len(rows),errors=len(rows)-len(yes),**totals,stops=dict(collections.Counter(x['stop'] for x in rows)))

def group(rows,*fields):
    key=lambda r:tuple(r[k] for k in fields)
    return {'|'.join(ks):summarize(list(v)) for ks,v in itertools.groupby(sorted(rows,key=key),key=key)}

def contrasts(rows):
    look={(r['model'],r['id'],r['policy']):r for r in rows if r['valid']}
    for p,q in itertools.combinations(POL,2):
        for m in MODELS+['both']:
            pairs=[(r,look[model,k,q]) for (model,k,j),r in look.items()
                if (m=='both' or m==model) and j==p and (model,k,q) in look]
            if not pairs:continue
            result={'left':p,'right':q,'model':m,'pairs':len(pairs)}
            for name in ['task','coverage','extra_turns','repeat','chars','calls','sent_V','sent_U']:
                ds=[a[name]-b[name] for a,b in pairs]
                result[name+'_gt']=sum(d>0 for d in ds)
                result[name+'_lt']=sum(d<0 for d in ds)
                result[name+'_diff']=sum(ds)
            yield result

def prefix(rows):
    # No public difference within the triple for a policy/model/domain before the first reply.
    for m,p,d in itertools.product(MODELS,POL,['retail','airline']):
        xs=[x for x in rows if x['model']==m and x['policy']==p and x['domain']==d and x['group'] in ('G1','G2','G3')]
        if not xs:continue
        reqs=[json.loads((P/'RAW_TRAJECTORIES'/x['source']).read_bytes())['api'][0].get('request') for x in xs]
        hashes={hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest() for x in reqs}
        direct=not first_question(T[xs[0]['id']]['visible'],p)
        if direct: assert len(hashes)==1
        yield dict(model=m,policy=p,domain=d,program_first=int(not direct),n=len(xs),
             distinct_requests=len(hashes),distinct_first_outputs=len(set(x['first_delegated'] for x in xs)),
             actions=' | '.join(x['group']+' '+x['first_delegated'] for x in xs))

def main():
    rows=[row(p) for p in sorted((P/'RAW_TRAJECTORIES').glob('*.json'))]
    ids={(r['model'],r['id'],r['policy']) for r in rows}
    assert len(ids)==len(rows)
    stats=dict(all=summarize(rows))
    for fields in [('policy',),('model',),('model','policy'),('domain','policy'),('group','policy'),('group',),('domain',)]:
        stats['_'.join(fields)]=group(rows,*fields)
    assert (P/'batch_end.json').exists(), 'Wait for the last request'
    b=json.loads((P/'batch_end.json').read_bytes())
    assert stats['all']['calls']==b['calls'] and stats['all']['completion']+stats['all']['prompt']==b['tokens']
    table(P/'TRIALS.csv',rows)
    table(P/'paired.csv',list(contrasts(rows)))
    table(P/'equal_input.csv',list(prefix(rows)))
    output(P/'summary.json',stats)
    print(stats['all'])
    for k,s in stats['model_policy'].items():
        print(k,*[s[key] for key in ('task','coverage','aligned','sent_A','sent_V','sent_U','extra_turns','repeat','chars','calls')])
if __name__=='__main__': main()
