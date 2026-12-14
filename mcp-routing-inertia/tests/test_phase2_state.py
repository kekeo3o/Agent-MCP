"""Synthetic unit fixtures only; not benchmark data or model evidence."""
import copy,json
from routing_inertia.common import ROOT,load
from routing_inertia.phase2.state import extraction_payload,evidence_audit,budget_state,FIELDS
from routing_inertia.phase2.history import Tokens
from routing_inertia.phase2.reporting import table

def test_extractor_is_candidate_blind():
    cfg=load(ROOT/'configs/phase2_state.json'); p=extraction_payload('original query','[0.0] completed result','state',cfg)
    user=json.loads(p['messages'][1]['content'])
    assert set(user)=={'original_user_task','completed_history_data'}
    assert 'candidate_tools' not in user and 'reference_next_tool' not in user
    assert p['max_tokens']==cfg['state']['extraction_output_tokens']
    assert p['temperature']==0

def test_summary_and_state_share_exact_source_and_budget():
    cfg=load(ROOT/'configs/phase2_state.json'); a=extraction_payload('Q','H','state',cfg); b=extraction_payload('Q','H','summary',cfg)
    assert a['messages'][1]==b['messages'][1] and a['max_tokens']==b['max_tokens']
    assert a['messages'][0]!=b['messages'][0]

def test_evidence_checks_do_not_claim_entailment():
    state={k:[] for k in FIELDS}; state['observed_facts']=[dict(text='Claim is not automatically judged',step_ids=[0],quote='document A')]; state['evidence_step_ids']=[0,8]
    history=[dict(calls=[dict(name='fixture_read',arguments={},observation='document A')])]
    audit=evidence_audit(json.dumps(state),history)
    assert audit['schema_valid'] and audit['invalid_step_ids']==[8]
    assert audit['quote_checks'][0]['literal_match']
    assert audit['semantic_review'].startswith('unreviewed')
    state['observed_facts'][0]['quote']='invented quote'
    assert evidence_audit(json.dumps(state),history)['unmatched_quotes']==1

def test_invalid_state_is_preserved_as_failure():
    assert not evidence_audit('{truncated',[])['json_valid']
    assert not evidence_audit('[]',[])['schema_valid']

def test_state_budget_drops_whole_claims_without_breaking_json_or_repairing():
    tok=Tokens(); original={k:[] for k in FIELDS}; original['observed_facts']=[{'text':'synthetic long fact '*80,'step_ids':[0],'quote':'synthetic quote'},{'text':'short fixture fact','step_ids':[0],'quote':'short'}]
    text,audit=budget_state(json.dumps(original),tok,128); parsed=json.loads(text)
    assert set(parsed)==set(FIELDS) and tok.n(text)<=128
    assert audit['whole_items_removed']>0
    assert all(item in original[k] for k,items in parsed.items() for item in items)
    raw='not valid JSON state'; text,audit=budget_state(raw,tok,128)
    assert text==raw and not audit['valid_source_json']
