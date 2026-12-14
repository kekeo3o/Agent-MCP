"""Synthetic metric fixtures only; never used as research benchmark data."""
from routing_inertia.phase3.exp13 import pair_metrics
from routing_inertia.phase3.exp14 import replace_identity_mentions,representations,names_for
from collections import Counter

def test_spillover_excludes_every_previously_called_tool():
    ctx=dict(oldservers={'A'},targetservers={'B'},seen={'a1','a2'},refs={'b1'})
    mapping={'a1':'A','a2':'A','a3':'A','b1':'B'}
    b=['b1','a1','a2','a3']; h=['a2','a3','a1','b1']
    m=pair_metrics(b,h,2,ctx,mapping)
    assert m['unused_old_new_count']==1
    assert m['crowd_reference']==1 and m['crowd_server']==1
    assert m['base_hit']==1 and m['history_hit']==0

def test_server_visibility_is_distinct_from_reference_matching():
    ctx=dict(oldservers={'A'},targetservers={'B'},seen={'a'},refs={'b1'})
    mapping={'a':'A','b1':'B','b2':'B'}
    m=pair_metrics(['b1','b2','a'],['b2','a','b1'],1,ctx,mapping)
    assert m['harm']==1 and m['server_exclusion']==0

def test_all_budget_cannot_exclude_a_present_reference_or_server():
    ctx=dict(oldservers={'A'},targetservers={'B'},seen={'a'},refs={'b'})
    m=pair_metrics(['b','a'],['a','b'],2,ctx,{'a':'A','b':'B'})
    assert m['harm']==m['server_exclusion']==m['delta_hhi']==0

def test_name_view_uses_catalog_server_and_keeps_function_collisions_distinct():
    ids=['multi_server_get_data','single_get_data'];mapping=dict(zip(ids,['multi_server','single']))
    schemas={x:dict(name=x,description='Get the requested record.',inputSchema={'type':'object','properties':{'record_id':{'type':'string'}}}) for x in ids}
    display,texts,*_=representations(ids,schemas,mapping,0,'fixture','N1','explicit_fields')
    assert all(x.startswith('get_data ') for x in display.values())
    assert len(set(display.values()))==2
    assert all('record_id' in text and 'Get the requested record.' in text for text in texts)

def test_random_display_group_sizes_preserved_without_changing_true_map():
    ids=['a_x','a_y','b_x'];mapping={'a_x':'a','a_y':'a','b_x':'b'}
    _,_,true=names_for(ids,mapping,2,'fixture','true');_,_,random=names_for(ids,mapping,2,'fixture','random')
    assert Counter(true.values())==Counter(random.values())
    assert mapping=={'a_x':'a','a_y':'a','b_x':'b'}

def test_audited_name_replacement_does_not_replace_inside_ordinary_words():
    assert replace_identity_mentions('xgit_get_datax git_get_data legitimate',{'git_get_data':'T1'})=='xgit_get_datax T1 legitimate'

def test_ranking_grammar_all_paths_are_valid_unique_allowed_ids():
    import importlib.util,json
    from pathlib import Path
    spec=importlib.util.spec_from_file_location('phase3_grammar_test',Path(__file__).resolve().parents[1]/'scripts/phase3_remote_infer.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    class Tok:
        eos_token_id=0
        def encode(self,text,**kwargs):return list(map(ord,text))
    class IDs:
        def __init__(self,v):self.v=v
        def tolist(self):return self.v
    grammar=m.RankingGrammar(Tok(),['T001','T002','T003'],2,2);pending=[[999,999]];complete=[]
    while pending:
        ids=pending.pop()
        for token in grammar(0,IDs(ids)):
            if token==0:complete.append(json.loads(''.join(map(chr,ids[2:]))))
            else:pending.append(ids+[token])
    assert len(complete)==6
    assert all(len(x['ranked_tool_ids'])==len(set(x['ranked_tool_ids']))==2 and set(x['ranked_tool_ids'])<={'T001','T002','T003'} for x in complete)
