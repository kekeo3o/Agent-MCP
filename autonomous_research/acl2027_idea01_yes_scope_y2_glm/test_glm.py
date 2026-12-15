"""Offline tests of the isolated ledger, exact Y2 transfer and approved-only admission."""
from .design import *
from . import probe
import pytest
from inspect import signature as call_signature

def test_panel():
    rows,controls=matrix([MODEL])
    check_old(rows,controls)
    assert check(rows,controls,[MODEL])['always_wait']==48
    assert all(c['model']==MODEL for c in rows+controls)
    assert len({c['id'] for c in rows+controls})==56

def test_isolation():
    assert controller.HERE==probe.HERE==gateway.HERE==HERE!=OLD
    assert call_signature(gateway.Gateway).parameters['root'].default==HERE
    assert controller.tracepath('synthetic',0).parent==HERE/'runs'
    assert gateway.LIMIT==230 and gateway.PRE_LIMIT==14 and gateway.TURNS==4
    assert controller.MOD.endswith('_y2_glm')
    assert 293+LIMIT<=700 and 26+PRE_LIMIT<=40
    assert gateway.config(MODEL)==dict(model=MODEL,temperature=0,max_tokens=16384,stream=False)
    with pytest.raises(PermissionError):gateway.Gateway()

def test_ceiling(tmp_path):
    log=gateway.Ledger(tmp_path/'mock.jsonl')
    log.pre=14
    with pytest.raises(RuntimeError):log.reserve('sim','pre',gateway.config(MODEL))
    log.ids=set(range(230))
    with pytest.raises(RuntimeError):log.reserve('sim','formal',gateway.config(MODEL))
