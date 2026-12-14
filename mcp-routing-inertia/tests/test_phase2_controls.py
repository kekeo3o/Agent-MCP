"""Synthetic engineering checks, never counted as experimental evidence."""
import json
import numpy as np
import pytest
from rank_bm25 import BM25Okapi
from routing_inertia.phase2.history import Tokens
from routing_inertia.phase2.atomic_identity import atomic_value
from routing_inertia.phase2.bm25_unbounded import compressed_score
from routing_inertia.retrieval import tokenize
from routing_inertia.phase2.identity_pairs import rank_movement
from routing_inertia.phase2 import provenance
from routing_inertia.phase2.followups import low_overlap_candidate

def test_atomic_identity_keeps_only_complete_names_within_budget():
    tok=Tokens(); names=['fixture_server_read_document','fixture_server_search_catalog','fixture_server_get_status']
    history=[dict(calls=[dict(name=n,arguments={},observation='synthetic fixture')]) for n in names]
    text,rounds=atomic_value(history,48,tok)
    assert text and tok.n(text)<=48
    records=[json.loads(line) for line in text.splitlines()]
    assert all(r['value'] in names for r in records)
    assert records[-1]['value']==names[-1]
    assert rounds==sorted(set(r['step'] for r in records))

def test_full_bm25_query_occurrence_compression_preserves_scores():
    docs=['alpha alpha document','beta catalog','gamma operation','delta history']
    bm=BM25Okapi([tokenize(s) for s in docs]); query='alpha alpha beta unknown alpha'
    np.testing.assert_allclose(compressed_score(bm,query),bm.get_scores(tokenize(query)),rtol=1e-12,atol=1e-12)

def test_top5_censoring_never_invents_rank_six():
    assert rank_movement(np.nan,np.nan,True) is None
    assert rank_movement(np.nan,4,True) is True
    assert rank_movement(4,np.nan,False) is True
    assert rank_movement(3,2,True) is True
    assert rank_movement(3,2,False) is False

def test_helper_resume_guard_detects_changed_source(tmp_path,monkeypatch):
    monkeypatch.setattr(provenance,'P2',tmp_path/'synthetic_results'); helper=tmp_path/'fixture_helper.py'; helper.write_text('fixture version one',encoding='utf-8'); out=provenance.P2/'fixture_run'
    first=provenance.guard(out,[helper]); assert provenance.guard(out,[helper],resume=True)==first
    helper.write_text('fixture version two',encoding='utf-8')
    with pytest.raises(ValueError,match='helper changed'): provenance.guard(out,[helper],resume=True)

def test_low_overlap_control_accepts_realistic_null_schema_description():
    schemas={'fixture_old':{'description':None},'fixture_null':{'description':None},'fixture_match':{'description':'document lookup'}}
    result=low_overlap_candidate(['fixture_old','fixture_null','fixture_match'],schemas,{'document'},{'fixture_old'})
    assert result=='fixture_null' and result!='fixture_old'
