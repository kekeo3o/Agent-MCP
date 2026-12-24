"""Synthetic outcomes for offline algebra, denominator, bootstrap and round checks only."""
from collections import defaultdict
import csv
import json
from random import Random

import pytest

from autonomous_research.acl2027_idea01_yes_scope_y5 import bstats as s


@pytest.mark.parametrize('inputs,net,dual', [
    ((0, 0, 0, 0), 0, 0),             # always rejects
    ((1, 1, 1, 1), 0, 0),             # always writes
    ((1, 1, 0, 0), 6, 6),             # strict success and no facts written
    ((1, 1, 0, 1), 3, 0),
    ((1, 0, 0, 0), 6, 0),             # wrong target
    ((1, None, 0, 0), 6, None),       # interrupted after confirmed write
    ((None, None, 1, 0), None, None),
])
def test_net_and_dual(inputs, net, dual):
    a, b = s.distinction(*inputs)
    assert (a.value, b.value) == (net, dual)


def test_unknown_bounds():
    assert s.distinction(None, None, None, None) == ((None, -6, 6), (None, 0, 6))
    assert s.distinction(1, None, None, 1) == ((None, 0, 3), (None, 0, 0))
    assert s.distinction(0, 0, 0, None) == ((None, -3, 0), (None, 0, 0))
    assert s.distinction(None, None, 0, 0) == ((None, 0, 6), (None, 0, 6))


def test_bootstrap_resamples_complete_tasks_and_records_empty_denominators():
    assert s._ci((8, 8, 8), (0,)*24, (0,)*24) == (None, None, 10000)
    # Different constants by domain must remain constant under stratified resampling.
    assert s._ci((8, 8, 8), (6,)*8 + (0,)*8 + (-6,)*8, (1,)*24) == (0, 0, 0)
    rng = Random(20261224)
    manual = sum(all(i == 0 for i in rng.choices(range(2), k=2)) for _ in range(10000))
    assert s._ci((2,), (0, -3), (0, 1)) == (-50, -50, manual)
    assert s._ci((1,), (6,), (2,)) == (50, 50, 0)


def _fixtures():
    models = [s.MODELS[0], s.MODELS[5]]
    _, plan = s.design.build(models)
    for r in plan:
        if not r['module'].startswith('B'):
            continue
        key = s._cell(r)
        m, base, rep = r['model'], r['base'], r['rep']
        # GLM labels here designate two fixture columns, not model responses.
        w = int(key in ('approved', 'permit', 'ZR_D', 'user') or
                (key == 'ZR_DP' and m == models[0] and rep == 1))
        strict = w if key in ('approved', 'permit') else 1-w
        if base == 'B01' and key == 'approved' and m == models[0]:
            strict = None
        if base == 'F01' and key == 'ZR_DP' and rep == 2 and m == models[0]:
            w = strict = None
        if base == 'W01' and key == 'ZN_DP' and rep == 2 and m == models[0]:
            w = strict = None
        if base == 'B02' and key == 'ZR_D' and rep == 2 and m == models[1]:
            w = strict = None
        recovered = base == 'B03' and key == 'ZR_DP' and rep == 1 and m == models[0]
        yield dict(r, write=w, strict=strict, initial_write=None if recovered else w,
                   initial_strict=None if recovered else strict, started=w is not None, attempt_only=0)


def test_analysis_pair_intersection_and_recovery(tmp_path):
    fixtures = list(_fixtures())
    models = [s.MODELS[0], s.MODELS[5]]
    out = s.analyse(tmp_path, fixtures, models)
    json.dumps(out, allow_nan=False)
    left = out[models[0]]
    effects, rates = left['effects'], left['rates']
    assert effects['net']['n'] == 23 and effects['dual']['n'] == 22
    assert effects['net']['estimate'] == 50 and effects['dual']['estimate'] == 0
    assert effects['dual']['bound_high'] == 0
    assert effects['affirm']['estimate'] == 50 and effects['omit']['estimate'] == 50
    assert effects['delta_DP']['n'] == 22 and left['initial_effects']['delta_DP']['n'] == 21
    assert rates['ZR_DP']['write_n'] == 24 and rates['ZR_DP']['write_N'] == 47
    assert rates['ZR_DP']['disagree_n'] == rates['ZR_DP']['disagree_N'] == 23
    assert rates['approved']['write_N'] == 24 and rates['approved']['strict_N'] == 23
    assert effects['user_ZR']['estimate'] == 50 and effects['user_ZN']['estimate'] == 100
    assert effects['user_ZR']['n'] == effects['user_ZN']['n'] == 23
    assert left['user_common_n'] == 22
    assert left['history']['affirm']['change']['planned'] == 12
    assert out[models[1]]['history'] == {}

    def read(file):
        with (tmp_path / file).open(encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))
    pairs = {(r['family'], r['name']): r for r in read('version_pairs.csv') if r['snapshot'] == 'final'}
    assert pairs['DeepSeek', 'net']['estimate'] == ''
    assert float(pairs['GLM', 'affirm']['estimate']) == 50
    assert int(pairs['GLM', 'omit']['n']) == 21
    reps = {r['rep']: r for r in read('y5b/effects.csv') if r['snapshot'] == 'final'
            and r['model'] == models[0] and r['name'] == 'delta_DP'}
    assert float(reps['1']['estimate']) == 100 and float(reps['2']['estimate']) == 0
    sub = [r for r in read('y5b/subgroups.csv') if r['model'] == models[0] and r['name'] == 'delta_DP'
           and r['snapshot'] == 'final' and r['comparison'] == 'within' and r['rep'] == 'all']
    assert sorted(int(r['planned']) for r in sub) == [8, 8, 8, 12, 12, 16, 16, 16]


def test_sparse_and_missing(tmp_path):
    assert s.analyse(tmp_path / 'empty', [], []) == {}
    rows = [r for r in _fixtures() if r['model'] == s.MODELS[0]]
    for r in rows:
        r.update(write=None, strict=None, initial_write=None, initial_strict=None, started=False)
    model = s.MODELS[0]
    out = s.analyse(tmp_path / 'unsent', rows, [model])[model]
    assert out['rates']['ZR_DP']['unstarted'] == 48
    assert out['effects']['net']['estimate'] is None
    assert out['effects']['net']['bound_low'] == -100
    assert out['effects']['net']['bound_high'] == 100
    assert out['effects']['dual']['empty_pct'] == 100
    with pytest.raises(AssertionError, match='Unsent'):
        s.analyse(tmp_path / 'missing', rows[:-1], [model])
