import copy
import pytest
from routing_inertia.phase2.history import Tokens,components,render,FACTORS
from routing_inertia.phase2.engine import map_ids
from routing_inertia.phase2.core import bootstrap,holm
import pandas as pd

def prefix(): return [{'calls':[{'name':'github_get_issue','arguments':{'q':'keep github_get_issue naturally'},'observation':[{'text':'Observed issue data '*100}]}]}]

def test_factorial_fields_never_reallocate():
    tok=Tokens(); v,a=components(prefix(),{'I':48,'A':64,'O':160},tok)
    assert v['O'] in render('query',v,'F001') and v['O'] in render('query',v,'F111')
    assert v['A'] in render('query',v,'F010') and v['A'] in render('query',v,'F111')
    assert render('query',v,'F000')=='query'
    assert all(x['retained_tokens']<=x['budget'] for x in a)

def test_prefix_excludes_future_targets():
    tok=Tokens(); old=prefix(); full=old+prefix(); changed=copy.deepcopy(full); changed[1]['calls'][0]['arguments']={'future':'new tool'}
    assert components(full[:1],{'I':48,'A':64,'O':160},tok)==components(changed[:1],{'I':48,'A':64,'O':160},tok)

def test_random_ids_independent_of_menu_position():
    a=map_ids(['a','b','c'],0,'task'); b=map_ids(['a','b','c'],1,'task')
    assert len(set(a.values()))==3 and a!=b and list(a.values())!=sorted(a.values())

def test_cluster_and_holm():
    r=bootstrap([1,1,-1],['a','a','b'],2000,0); assert r['n_tasks']==2 and r['ci_low']==-1 and r['ci_high']==1
    f=holm(pd.DataFrame({'family':['a']*3,'p_value':[.01,.04,.2]})); assert f.p_holm.tolist()==[.03,.08,.2]

def test_factorial_contrast_algebra():
    from routing_inertia.phase2.statistics import contrast_weights
    values={c:2*int(c[1])+3*int(c[2])+5*int(c[3])+7*int(c[1])*int(c[3]) for c in FACTORS}
    assert sum(values[c]*w for c,w in contrast_weights((0,)).items())==5.5
    assert sum(values[c]*w for c,w in contrast_weights((0,2)).items())==7

def test_llm_output_validation_and_local_only():
    from routing_inertia.phase2.llm import parse_output,post
    allowed={'T1','T2','T3','T4','T5'}
    assert parse_output('{"ranked_tool_ids":["T1","T2","T3","T4","T5"]}',allowed)[1]
    assert 'duplicate_ids' in parse_output('{"ranked_tool_ids":["T1","T1","T3","T4","T5"]}',allowed)[2]
    assert 'nonexistent_ids' in parse_output('{"ranked_tool_ids":["X","T2","T3","T4","T5"]}',allowed)[2]
    assert not parse_output('refuse',allowed)[1]
    with pytest.raises(ValueError,match='local'): post('http://127.0.0.1:80@invalid.example','/v1/chat/completions',{})

def test_llm_prompt_does_not_accept_reference_labels():
    from routing_inertia.phase2.llm import prompt_payload
    cfg={'llm':{'max_output_tokens':128,'temperature':0,'seed':0}}
    p=prompt_payload('original','completed only',[{'id':'T1','name':'real_tool'}],cfg)
    serialized=__import__('json').dumps(p)
    assert 'reference_next_tool' not in serialized and 'GTFA_CLAIMS' not in serialized and 'future' not in serialized

def test_structured_records_are_not_cut_into_invalid_json():
    tok=Tokens(); v,_=components(prefix()*4,{'I':48,'A':64,'O':160},tok,True)
    for text in v.values():
        for line in text.splitlines(): assert isinstance(__import__('json').loads(line),dict)

def test_bootstrap_pivot_index_is_not_duplicated_as_column():
    index=pd.MultiIndex.from_tuples([('a',1),('a',2),('b',1)],names=['task_id','step_id'])
    r=bootstrap(pd.Series([1,1,-1],index=index),index.get_level_values('task_id'),2000,0)
    assert r['n']==3 and r['n_tasks']==2
