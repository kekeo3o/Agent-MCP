"""Post hoc upper bound specific to the message templates. No model calls."""
from design import tasks,native_args
from protocol import question
from protocol import answer,rule_prior
from prepare import run, P
import json

def decide(v,question_name,reply):
    if not question_name:
        return rule_prior(v)
    if 'Leave everything unchanged' in reply:
        return 'close'
    found=[s for s,desc in v['plans'].items() if desc in reply]
    if found:
        assert len(found)==1
        return found[0]
    if 'is fine as a payment method.' in reply:
        return rule_prior(v) or 'original'
    raise ValueError('no fixed grammar match')

def main():
    out=[]
    cases=[]
    for t in tasks():
        v=t['visible']
        q=None if rule_prior(v) else 'open'
        prompt=question(v,q) if q else ''
        reply=answer(v,t['private']['target'],q)[0] if q else ''
        choice=decide(v,q,reply)
        a=[] if choice=='close' else [native_args(v['domain'],choice,v['route'])]
        cases.append(dict(domain=v['domain'],sequence=[t['initial_native']]+a))
        out.append(dict(id=t['id'],action=choice,prompt=prompt,reply=reply,turns=int(bool(q)),chars=len(prompt+reply)))
    # Independent native re-execution, never sharing state between cells.
    checks=run(cases)
    for t,r,seq in zip(tasks(),out,checks):
        assert not seq[0]['ok']
        if len(seq)>1:
            e=seq[1]
            assert e['ok']
            rec=e['receipt']
            if t['visible']['domain']=='retail':
                matched=(rec['status']=='return requested' and rec['return_payment_method_id']==e['args']['payment_method_id']
                         and rec['return_items']==sorted(e['args']['item_ids']))
            else:
                matched=(rec['total_baggages']==e['args']['total_baggages'] and
                    rec['payment_history'][-1]==dict(amount=e['args']['nonfree_baggages']*50,payment_id=e['args']['payment_id']))
        else: matched=r['action']=='close'
        r.update(target_ok=matched and r['action']==t['private']['target'],execution=seq)
    result=dict(kind='Post hoc deterministic template control, no LLM',
        tasks=len(out),turns=sum(r['turns'] for r in out),chars=sum(r['chars'] for r in out),
        success=sum(r['target_ok'] for r in out),records=out)
    path=P/'template_check.json'
    if path.exists(): assert json.loads(path.read_bytes())==result
    else: path.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print({k:v for k,v in result.items() if k!='records'})

if __name__=='__main__': main()
