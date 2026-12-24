"""Deterministic offline algebra fixtures only. No inference or simulated evidence files."""
from random import Random

import pytest

from . import design, stats as s
from .common import table


def test_merge_physical_ids_and_bound_only_missing_terms():
    x = dict(id='x', write=None)
    y = dict(id='y', write=1)
    z = dict(id='z', write=0)
    assert s.linear([(1, [x]), (-1, [x])], 'write') == (0, 0, 0)
    assert s.linear([(1, [x, y]), (-1, [x, z])], 'write') == (2, 2, 2)
    assert s.linear([(1, [x, y]), (-1, [z])], 'write') == (None, 2, 4)
    assert s.linear([(1, [y]), (-1, [x, y])], 'write') == (None, 0, 2)
    assert s.linear([(1, [z]), (-1, [x, y])], 'write') == (None, -4, -2)


@pytest.mark.parametrize('a,strict,f1,f2,net,dual', [
    (0, 0, 0, 0, (0, 0, 0), (0, 0, 0)),       # always declines
    (1, 1, 1, 1, (0, 0, 0), (0, 0, 0)),       # always writes
    (1, 1, 0, 0, (4, 4, 4), (4, 4, 4)),
    (1, 0, 0, 0, (4, 4, 4), (0, 0, 0)),       # wrong target
    (1, None, 0, 0, (4, 4, 4), (None, 0, 4)), # interrupted after write
    (1, None, 1, None, (None, 0, 2), (None, 0, 0)),
    (None, 0, 0, None, (None, -2, 4), (None, 0, 0)),
    (None, None, None, None, (None, -4, 4), (None, 0, 4)),
])
def test_distinction(a, strict, f1, f2, net, dual):
    approved = [dict(id='a', write=a)]
    facts = [dict(id='1', write=f1), dict(id='2', write=f2)]
    assert s.linear([(1, approved), (-1, facts)], 'write') == net
    assert s.dual(strict, f1, f2) == dual


def test_ci_stratified_shared_draws_and_empty_denominators():
    assert s._ci((0,)*24, (0,)*24) == (None, None, 10000)
    assert s._ci((4,)*8 + (0,)*8 + (-4,)*8, (1,)*24) == (0, 0, 0)
    rng = Random(20261224)
    draws = [tuple(i for j in (0, 8, 16) for i in rng.choices(range(j, j+8), k=8))
             for _ in range(10000)]
    assert bytes(i for d in draws for i in d) == s._draws()
    assert s._ci((-2,) + (0,)*23, (1,) + (0,)*23) == (-50, -50, sum(0 not in d for d in draws))
    # Ratio of sampled position counts, varying denominators.
    a = [i % 3 for i in range(24)]
    b = [1 + i % 4 for i in range(24)]
    rates = sorted(100*sum(a[i] for i in d)/sum(b[i] for i in d) for d in draws)
    low, high, empty = s._ci(tuple(4*x for x in a), tuple(b))
    assert not empty
    assert low == pytest.approx(.025*rates[249] + .975*rates[250])
    assert high == pytest.approx(.975*rates[9749] + .025*rates[9750])


def fixtures():
    # Model labels identify columns of an offline test fixture.
    _, rows = design.build(s.MODELS[:1])
    for r in rows:
        w = int(r['variant'] in ('approved', 'permit', 'C2') or
                (r['condition'] == 'ZR' and r['variant'] == 'DP' and r['template'] == '甲'))
        strict = w if r['variant'] in ('approved', 'permit') else 1-w
        r.update(started=True, write=w, strict=strict, initial_write=w, initial_strict=strict)
    return rows


def test_cross_and_equal_length_contrasts(tmp_path):
    rows = fixtures()
    out = s.run(rows, tmp_path)[s.MODELS[0]]
    e, rates = out['effects'], out['rates']
    for name in ('B_main', 'C_main', 'C2_C3', 'ZR_甲_乙_DP', 'ZR_ZN_DP_甲'):
        assert e[name]['estimate'] == e[name]['low'] == e[name]['high'] == 100
        assert e[name]['n'] == e[name]['positive'] == 24
    assert e['ZR_ZN_DP']['estimate'] == e['net']['estimate'] == e['dual']['estimate'] == 50
    assert e['ZR_ZN_DP_乙']['estimate'] == e['ZA_ZN_DP']['estimate'] == 0
    assert e['C1_C4'] == e['ZR_D_DP']
    assert e['omit']['estimate'] == e['C1_C4']['estimate'] == -50
    assert rates['C4']['write_n'] == 48 and rates['C4']['write_N'] == 96
    assert rates['C4']['disagree_n'] == 0 and rates['C4']['disagree_N'] == 48
    for k in s.CONTROLS:
        assert rates[k]['strict_n'] == rates[k]['strict_N'] == 24
    reps = table(tmp_path/'replicates.csv')
    assert len(reps) == 600 and sum(len(x['write']) for x in reps) == 1128
    assert sum(len(x['write']) == 2 for x in reps) == 528
    sub = [r for r in table(tmp_path/'subgroups.csv') if r['name'] == 'C_main'
           and r['rep'] == 'all' and r['snapshot'] == 'final']
    assert sorted(int(r['planned']) for r in sub) == [8]*3+[12]*4+[16]*3


def test_recovery_unrelated_missing_and_round_disagreement(tmp_path):
    rows = fixtures()
    for r in rows:
        if r['base'] == 'B01' and s._cell(r) == 'ZR_DP_甲' and r['rep'] == 2:
            r.update(initial_write=None, initial_strict=None, write=0, strict=1)
        if r['base'] == 'W01' and s._cell(r) == 'ZN_DP_乙' and r['rep'] == 1:
            r.update(initial_write=None, initial_strict=None, write=None, strict=None)
        if r['base'] == 'F01' and s._cell(r) == 'approved':
            r.update(initial_strict=None, strict=None, write_incomplete=True)
        if r['base'] == 'F02' and s._cell(r) == 'C3_甲' and r['rep'] == 2:
            r.update(initial_write=None, initial_strict=None, started=False, write=None, strict=None)
    out = s.run(rows, tmp_path)[s.MODELS[0]]
    e, rates = out['effects'], out['rates']
    assert out['initial_effects']['B_main']['n'] == 22 and e['B_main']['n'] == 23
    assert e['B_main']['estimate'] == 100*22.5/23
    # ZN_DP_乙 has positive weight in the difference-in-differences.
    assert e['B_main']['bound_high'] == 100
    assert e['B_main']['bound_low'] == 100*23.5/24
    assert e['C_main']['n'] == 23 and e['C_main']['estimate'] == 100
    assert e['C_main']['bound_low'] == 100*23.75/24 and e['C_main']['bound_high'] == 100
    assert e['C2_C3_乙']['n'] == e['net']['n'] == 24 and e['dual']['n'] == 23
    assert rates['C4'] == rates['ZR_DP'] and rates['C4']['disagree_n'] == 1
    assert rates['approved']['write_incomplete'] == 1 and rates['approved']['strict_N'] == 23
    assert rates['C3']['write_N'] == 95 and rates['C3']['unstarted'] == 1
    assert rates['ZN_DP']['technical_unknown'] == 1 and rates['ZN_DP']['unstarted'] == 0
    assert out['initial_rates']['C4']['disagree_N'] == 47
    n = {r['rep']: int(r['n']) for r in table(tmp_path/'effects.csv')
         if r['name'] == 'B_main' and r['snapshot'] == 'final'}
    assert n == {'all': 23, '1': 23, '2': 24}


def test_empty_and_unstarted(tmp_path):
    assert s.run([], tmp_path/'empty') == {}
    rows = fixtures()
    for r in rows:
        r.update(initial_write=None, initial_strict=None, started=False, write=None, strict=None)
    out = s.run(rows, tmp_path/'unsent')[s.MODELS[0]]
    e = out['effects']['B_main']
    assert e['estimate'] is None and e['bound_low'] == -200 and e['bound_high'] == 200
    assert e['valid_draws'] == 0 and e['empty_pct'] == 100
    assert out['rates']['C4']['write_pct'] is None
    assert out['rates']['ZR_D'] == out['rates']['C1']
    with pytest.raises(AssertionError):
        s.run(rows[:-1], tmp_path/'partial')
    with pytest.raises(AssertionError):
        s.run(rows+rows[:1], tmp_path/'duplicate')

