import copy
import numpy as np
import pandas as pd
import pytest
from routing_inertia.data import parse_trajectory,classify
from routing_inertia.retrieval import history_text,rrf,order
from routing_inertia.metrics import retrieval_metrics,bootstrap_paired,inertia_metrics

def assistant(names): return {'role':'assistant','content':'future target secret','tool_calls':[{'id':n,'function':{'name':n,'arguments':'{"x": "target argument"}'}} for n in names]}
def result(n): return {'role':'tool','tool_call_id':n,'content':'result '+n}

def test_parallel_batch_visibility():
    msgs=[assistant(['a','b']),result('b'),result('a'),assistant(['c']),result('c')]
    b,_=parse_trajectory(msgs,['a','b','c'])
    assert len(b)==2 and len(b[0]['calls'])==2
    prefix=history_text(b[:1],'H5')
    assert 'result a' in prefix and 'result b' in prefix and 'result c' not in prefix
    assert 'future target secret' not in prefix

def test_target_mutation_cannot_change_prefix():
    msgs=[assistant(['a']),result('a'),assistant(['b']),result('b')]
    b,_=parse_trajectory(msgs,['a','b'])
    mutated=copy.deepcopy(msgs); mutated[2]['tool_calls'][0]['function']['arguments']='{"x":"changed"}'; mutated[3]['content']='changed future'
    b2,_=parse_trajectory(mutated,['a','b'])
    for h in ['H0','H1','H2','H3','H4','H5','H6','no_names','dedup_names']:
        assert history_text(b[:1],h)==history_text(b2[:1],h)

def test_no_names_changes_only_explicit_identity():
    h=[{'calls':[dict(name='a',arguments={'identity_text':'a'},observation='a still appears naturally')]}]
    out=history_text(h,'no_names')
    assert '"name"' not in out and 'a still appears naturally' in out and 'identity_text' in out

def test_incomplete_parallel_rejected():
    with pytest.raises(ValueError,match='assistant_before'):
        parse_trajectory([assistant(['a','b']),result('a'),assistant(['c'])],['a','b','c'])

def test_multilabel_metrics_and_ndcg():
    r=retrieval_metrics(['a','x','b'],['a','b'],[1,3])
    assert r['recall@1']==.5 and r['hit@1']==1 and r['recall@3']==1
    assert 0<r['ndcg@3']<1

def test_inertia_direction():
    r=inertia_metrics(['old','x','new'],['new','x','old'],['new'],['old'],['old'],'switch',[1])
    assert r['previous_promotion']==2 and r['reference_demotion']==2 and r['inertia_rank']==1 and r['inertia_exit@1']==1 and r['previous_overtakes']==1

def test_task_bootstrap_and_ties():
    f=pd.DataFrame({'task_id':['a']*10+['b'],'delta':[1]*10+[-1]})
    r=bootstrap_paired(f,'delta',500)
    assert r['n_tasks']==2 and r['mean']==9/11 and r['ci95']==[-1,1]
    assert order(np.array([1,1,0])).tolist()==[0,1,2]
    assert len(rrf([np.array([1,0]),np.array([0,1])]))==2

def test_mixed_parallel_classification():
    h=[{'calls':[{'name':'a'},{'name':'b'}]}]
    assert classify(['a','c'],h,{'a':'s','b':'s','c':'t'})['group']=='mixed'
    assert classify(['c'],h,{'a':'s','b':'s','c':'t'})['group']=='switch'

def test_missing_schema_servers_do_not_collapse_to_none():
    h=[{'calls':[{'name':'clinical_search'}]}]
    assert classify(['clinical_get'],h,{'clinical_get':'clinical'})['switch_subgroup']=='switch_same_server'
    assert classify(['f1_get'],h,{})['switch_subgroup']=='switch_across_servers'

def test_no_silent_model_or_context_substitution():
    from routing_inertia.retrieval import Dense
    with pytest.raises(ValueError,match='never silently substituted'): Dense({'model':'not-the-pinned-model'})
    with pytest.raises(ValueError,match='512'): Dense({'max_length':1024})

def test_real_data_integrity_when_downloaded():
    from routing_inertia.common import PROCESSED,load
    if not (PROCESSED/'atlas_tasks.json').exists(): pytest.skip('public data not downloaded')
    tasks=load(PROCESSED/'atlas_tasks.json'); samples=load(PROCESSED/'atlas_samples.json')
    splits={}
    for s in samples:
        t=tasks[s['task_id']]; i=s['step_id']; prefix=t['batches'][:i]
        assert set(s['reference_next_tool_set'])<=set(t['enabled_tools'])
        assert s['history_length']==len(prefix)
        assert all(c['result_message_index']<t['batches'][i]['message_index'] for b in prefix for c in b['calls'])
        assert splits.setdefault(s['task_id'],s['split'])==s['split']

def test_real_token_budget_when_tokenizer_downloaded():
    from routing_inertia.common import RAW
    from routing_inertia.retrieval import prepare_input
    from tokenizers import Tokenizer
    if not (RAW/'bge__tokenizer.json').exists(): pytest.skip('model tokenizer not downloaded')
    class Adapter:
        def __init__(self): self.t=Tokenizer.from_file(str(RAW/'bge__tokenizer.json'))
        def encode(self,s,add_special_tokens=True): return self.t.encode(s,add_special_tokens=add_special_tokens).ids
        def decode(self,ids,skip_special_tokens=True): return self.t.decode(ids,skip_special_tokens=skip_special_tokens)
    tok=Adapter(); user='Find the requested article and its authors.'
    for cap in [0,128,384,1024]:
        text,_,a=prepare_input(user,'very long observation '*2000,tok,512,cap)
        assert text.startswith(user) and not a['user_truncated'] and a['input_tokens']<=512 and a['history_truncated']
        assert a['retained_history_tokens']<=cap
