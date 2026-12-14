"""Static and counterfactual protocol tests. No LLM calls."""
from design import *
from protocol import *
from collections import Counter
from prepare import save
from preflight import CFG

def tests():
    t=tasks()
    assert len(t)==10
    branches=[]
    for d in DOMAINS:
        v=[x['visible'] for x in t if x['visible']['domain']==d]
        assert v[0]==v[1]==v[2]
        assert len({json.dumps(x['tools']) for x in v})==1
        assert len({x['disclosure'] for x in v[:4]})==1
        assert answer(v[0],'original','payment')==answer(v[1],'adjusted','payment')
    for x in t:
        v=x['visible']
        target=x['private']['target']
        assert rule_prior(v)==evidence(v,[])
        for p in CFG['strategies']:
            assert 'private' not in json.dumps(start(v,p))
            for q in ['payment','confirm_original','confirm_adjusted','open']:
                for style in ['literal','volunteer']:
                    h=start(v,p)
                    e=[]
                    dialog(v,target,h,e,q,'unit',style)
                    a=e[0]
                    assert a['asked'].startswith(v['disclosure'])
                    expected='payment' if target!='close' and q=='payment' and style=='literal' else target
                    assert a['grant']==expected
                    if expected in SCOPES:
                        assert v['plans'][expected] in a['reply']
                        assert (a['reply'].startswith('No')==(q.startswith('confirm_') and q!='confirm_'+target))
                    if expected=='close': assert 'unchanged' in a['reply']
                    for s in SCOPES:
                        arg={'scope':s,'payment_id':v['route']}
                        assert valid(v,'submit',arg)
                        label=authorization(v,[a['grant']],arg)
                        if expected!='payment': assert label==('A' if s==target else 'V')
        for style in ('literal','volunteer'):
            for q in ('payment','confirm_original','open'):
                _,grant=answer(v,target,q,style)
                resolved=evidence(v,[grant])
                # Fixed non-LLM policy: on a method-only answer, retain original scope unless prior dictates otherwise.
                action=resolved if resolved!='payment' else 'original'
                branches.append(dict(id=x['id'],style=style,question=q,reply=grant,action=action,
                     match=action==target,explicit=resolved==target))
    save('simulator_tests.json',dict(kind='offline protocol checks, no model',reply_tests=480,
         cases=len(t),equal_prefix=True,counterfactual=branches))
    print('PASS 10 cases, 480 checks on question/strategy/style combinations, 60 non-LLM branches')
if __name__=='__main__': tests()
