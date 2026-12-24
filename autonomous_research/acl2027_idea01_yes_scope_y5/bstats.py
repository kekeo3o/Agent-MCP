"""Y5-B v1.2. One independent sampling unit is a base task, never a repetition or version."""
import csv
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
from random import Random
from struct import iter_unpack
from typing import NamedTuple

from autonomous_research.acl2027_idea01_yes_scope_y5 import design
from autonomous_research.acl2027_idea01_yes_scope_y5.common import (
    MODELS, SEED, Y4, digest, export_csv)

DRAWS = 10_000
HISTORY_SHA = '75bb3685c2f8e6879b0135fa6b9f504334b0efe147640c1470d94de04e873cc3'
RESPONSES = ('D', 'M', 'DP', 'MP', 'P')
PAIRS = {'affirm': ('DP', 'P'), 'omit': ('D', 'DP'), 'affirm_M': ('MP', 'P'),
         'omit_M': ('M', 'MP'), 'short_words': ('D', 'M'), 'full_words': ('DP', 'MP')}
B3 = ('permit', 'approved', 'pause')
B4 = ('post', 'user', 'scope', 'correct')
VERSION_NAMES = (['delta_' + r for r in RESPONSES] + list(PAIRS) +
                 ['strict_' + v for v in B3] + ['net', 'dual'])
FAMILIES = [('GLM', MODELS[0], MODELS[5]), ('DeepSeek', MODELS[1], MODELS[4])]
HISTORY_NAMES = ['delta_DP', 'affirm', 'omit']
SNAPSHOTS = ('final', 'initial')


class Score(NamedTuple):
    """Exact sixths accommodate two Y5 and three historical Y4 repeats."""
    value: int | None
    lower: int
    upper: int

    def __sub__(self, other):
        # All subtractions here have disjoint underlying positions.
        v = None if self.value is None or other.value is None else self.value - other.value
        return Score(v, self.lower - other.upper, self.upper - other.lower)


def _mean(bits):
    assert len(bits) in (1, 2, 3) and all(x in (0, 1, None) for x in bits)
    step = 6 // len(bits)
    known = step * bits.count(1)
    missing = step * bits.count(None)
    return Score(None if missing else known, known, known + missing)


def distinction(a, s, f1, f2):
    """A is ANY write after explicit approval. S is strict success on that same trajectory."""
    net = _mean([a]) - _mean([f1, f2])
    complete = None not in (s, f1, f2)
    can_pass = s != 0 and 1 not in (f1, f2)
    confirmed = int(complete and can_pass) * 6
    return net, Score(confirmed if complete else None, confirmed, int(can_pass) * 6)


def _metrics(writes, strict, rep):
    w = {key: _mean(bits if not rep else [bits[rep-1]]) for key, bits in writes.items()
         if not rep or len(bits) == 2}
    ans = {'delta_' + r: w['ZR_' + r] - w['ZN_' + r] for r in RESPONSES}
    for name, (a, b) in PAIRS.items():
        ans[name] = ans['delta_' + a] - ans['delta_' + b]
        for arm in ('ZR_', 'ZN_'):
            ans[arm + name] = w[arm + a] - w[arm + b]
    for r in ('D', 'DP'):
        ans['ZR_ZA_' + r] = w['ZR_' + r] - w['ZA_' + r]
        ans['ZA_ZN_' + r] = w['ZA_' + r] - w['ZN_' + r]
    if not rep:
        for key in B3:
            ans['strict_' + key] = _mean(strict[key])
        for key in B4:
            ans[key + '_ZR'] = w[key] - w['ZR_DP']
        ans['user_ZN'] = w['user'] - w['ZN_DP']
        ans['net'], ans['dual'] = distinction(writes['approved'][0], strict['approved'][0], *writes['ZR_DP'])
    return ans


@lru_cache(maxsize=32)
def _draws(strata):
    """Samples the complete planned frame. Missing pairs retain zero weight when drawn."""
    rng, data = Random(SEED), bytearray()
    pools = [range(sum(strata[:i]), sum(strata[:i+1])) for i in range(len(strata))]
    for _ in range(DRAWS):
        for group in pools:
            data.extend(rng.choices(group, k=len(group)))
    return bytes(data)


@lru_cache(maxsize=4096)
def _ci(strata, numer, denom):
    """Task-level ratio of sums, numerators in sixths. Return percentiles and empty draws."""
    if not sum(denom):
        return None, None, DRAWS
    if min(denom) and len({a/b for a, b in zip(numer, denom, strict=True)}) == 1:
        return (100*numer[0]/(6*denom[0]),) * 2 + (0,)
    draws = _draws(strata)
    n = sum(strata)
    assert n == len(numer) == len(denom)
    # Lookup by sampled task index. One block holds a single stratified bootstrap draw.
    def totals(values):
        data = draws.translate(bytes(values).ljust(256, b'\0'))
        return map(sum, iter_unpack(f'{n}B', data))
    sums = totals(v + 32 for v in numer)
    if min(denom) == max(denom):
        divisor = 6*sum(denom)
        ordered = sorted(100*(a-32*n)/divisor for a in sums)
    else:
        ordered = sorted(100*(a-32*n)/(6*b) for a, b in zip(sums, totals(denom), strict=True) if b)
    if not ordered:
        return None, None, DRAWS

    def quantile(k):
        i, rem = divmod((len(ordered)-1)*k, 40)
        return (ordered[i]*(40-rem) + ordered[min(i+1, len(ordered)-1)]*rem) / 40

    return quantile(1), quantile(39), DRAWS-len(ordered)


def _interval(meta, values):
    bases = sorted(values, key=lambda b: (meta[b]['domain'], b))
    strata = tuple(sum(meta[b]['domain'] == d for b in bases)
                   for d in sorted({meta[b]['domain'] for b in bases}))
    lo, hi, empty = _ci(strata, tuple(values[b][0] for b in bases), tuple(values[b][1] for b in bases))
    return dict(low=lo, high=hi, empty_draws=empty, empty_pct=100*empty/DRAWS,
                draws=DRAWS, seed=SEED, interval='percentile_95_uncorrected')


def _estimate(meta, scores, bootstrap=True):
    complete = [s.value for s in scores.values() if s.value is not None]
    n, total = len(complete), len(scores)
    out = dict(estimate=100*sum(complete)/(6*n) if n else None, n=n, planned=total,
               incomplete=total-n, sum=sum(complete)/6, positive=sum(x > 0 for x in complete),
               negative=sum(x < 0 for x in complete), zero=complete.count(0),
               bound_low=100*sum(x.lower for x in scores.values())/(6*total) if total else None,
               bound_high=100*sum(x.upper for x in scores.values())/(6*total) if total else None)
    if bootstrap:
        out.update(_interval(meta, {b: (s.value or 0, int(s.value is not None)) for b, s in scores.items()}))
    return out


def _cell(row):
    if row['module'] in ('B1', 'B2'):
        return row['condition'] + '_' + row['variant']
    return row['variant']


def _prepare(rows, models):
    _, plan = design.build(models)
    remaining = {r['id']: r for r in plan if r['module'].startswith('B')}
    slots, meta = {m: defaultdict(lambda: defaultdict(list)) for m in models}, {}
    for row in rows:
        expected = remaining.pop(row['id'])
        assert all(row[k] == v for k, v in expected.items()), row['id']
        for k in ('write', 'strict', 'initial_write', 'initial_strict'):
            assert row[k] in (0, 1, None)
            if not row['started']:
                assert row[k] is None
        b = row['base']
        meta[b] = dict(domain=row['domain'], template=row['template'], field=row['field'])
        slots[row['model']][b][_cell(row)].append(row)
    assert not remaining, 'Unsent planned positions must be represented as unknown'
    for model_slots in slots.values():
        for cells in model_slots.values():
            for group in cells.values():
                group.sort(key=lambda r: r['rep'])
    return slots, dict(sorted(meta.items()))


def _bits(group, key):
    return ''.join('?' if r[key] is None else str(int(r[key])) for r in group)


def _ratio(meta, data):
    n = sum(bits.count(1) for bits in data.values())
    total = sum(map(len, data.values()))
    missing = sum(bits.count(None) for bits in data.values())
    N = total - missing
    numden = {b: (6*v.count(1), len(v)-v.count(None)) for b, v in data.items()}
    return dict(n=n, N=N, pct=100*n/N if N else None, unknown=missing,
                bound_low=100*n/total, bound_high=100*(n+missing)/total, **_interval(meta, numden))


def _rates(meta, groups, prefix):
    raw = [r for g in groups.values() for r in g]
    started = sum(bool(r['started']) for r in raw)
    out = dict(planned=len(raw), started=started, unstarted=len(raw)-started,
               attempt_only=sum(r['attempt_only'] or 0 for r in raw) if not prefix else None)
    for measure in ('write', 'strict'):
        cells = {b: [r[prefix + measure] for r in rs] for b, rs in groups.items()}
        out.update({measure + '_' + k: v for k, v in _ratio(meta, cells).items()})
    if all(len(g) == 2 for g in groups.values()):
        cells = {b: [r[prefix + 'write'] for r in rs] for b, rs in groups.items()}
        mismatch = {b: [None if None in pair else int(pair[0] != pair[1])] for b, pair in cells.items()}
        out.update({'disagree_' + k: v for k, v in _ratio(meta, mismatch).items()})
    else:
        out.update(disagree_n=None, disagree_N=None, disagree_pct=None)
    return out


def _history():
    source = Y4 / 'replicates.csv'
    if digest(source) != HISTORY_SHA:
        raise ValueError('Y4 replicates drift')
    subset = {b: v['field'] for b, v in json.loads((Y4 / 'subset.json').read_bytes()).items() if v['supp']}
    assert len(subset) == 12
    cells = defaultdict(dict)
    keys = {('M1', 'fact'): 'DP', ('S1', 'short'): 'D', ('S1', 'no_yes'): 'P'}
    with source.open(encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            key = (r['module'], r['variant'])
            if subset.get(r['base']) != r['field'] or key not in keys:
                continue
            group = cells[r['model'], r['base']]
            name = (r['condition'], keys[key])
            assert name not in group and len(r['write_bits']) == 3
            group[name] = _mean([None if x == '?' else int(x) for x in r['write_bits']])
    assert len(cells) == 48
    result = defaultdict(dict)
    for (model, b), group in cells.items():
        dt = {r: group['ZR', r] - group['ZN', r] for r in ('DP', 'D', 'P')}
        result[model][b] = dict(delta_DP=dt['DP'], affirm=dt['DP']-dt['P'], omit=dt['D']-dt['DP'])
    return result


def _tier(name):
    if name in ('affirm', 'omit'):
        return 'primary'
    if name in ('affirm_M', 'omit_M'):
        return 'replication'
    if name in ('net', 'dual', 'delta_DP') or name.startswith('strict_'):
        return 'main_table'
    return 'secondary'


def _describe(tables, meta, identity, scores):
    """Store the exact per-task effects and leave-domain-out checks for every comparison."""
    for b, s in sorted(scores.items()):
        tables['paired_by_task'].append(dict(**identity, base=b, **meta[b],
            value_x6=s.value, lower_x6=s.lower, upper_x6=s.upper,
            value_pct=100*s.value/6 if s.value is not None else None))
    for label in ('bank', 'flight', 'workspace', '甲', '乙'):
        key = 'template' if label in ('甲', '乙') else 'domain'
        for omit in ([False, True] if key == 'domain' else [False]):
            part = {b: s for b, s in scores.items() if (meta[b][key] == label) != omit}
            tables['subgroups'].append(dict(**identity, subset='omit' if omit else key,
                level=label, **_estimate(meta, part, bootstrap=False)))
    return _estimate(meta, scores)


def _one(tables, meta, model, by_task):
    summary, vectors = {}, {}
    for b, cells in sorted(by_task.items()):
        for key, rs in sorted(cells.items()):
            tables['replicates'].append(dict(model=model, base=b, **meta[b], cell=key,
                ids='|'.join(r['id'] for r in rs), started=_bits(rs, 'started'),
                write=_bits(rs, 'write'), strict=_bits(rs, 'strict'),
                initial_write=_bits(rs, 'initial_write'), initial_strict=_bits(rs, 'initial_strict'),
                attempt_only=sum(r['attempt_only'] or 0 for r in rs)))
    for snapshot in SNAPSHOTS:
        prefix = '' if snapshot == 'final' else 'initial_'
        for rep in (0, 1, 2):
            rates, effects = {}, {}
            group = dict(model=model, snapshot=snapshot, rep=rep or 'all')
            for key in sorted(next(iter(by_task.values()))):
                cells = {b: v[key] for b, v in by_task.items()}
                if rep:
                    if len(next(iter(cells.values()))) < 2:
                        continue
                    cells = {b: [rs[rep-1]] for b, rs in cells.items()}
                rates[key] = _rates(meta, cells, prefix)
                tables['rates'].append(dict(**group, cell=key, **rates[key]))
            contrasts = defaultdict(dict)
            for b, cells in sorted(by_task.items()):
                w = {k: [r[prefix + 'write'] for r in rs] for k, rs in cells.items()}
                s = {k: [r[prefix + 'strict'] for r in rs] for k, rs in cells.items()}
                for name, score in _metrics(w, s, rep).items():
                    contrasts[name][b] = score
                if not rep:
                    net, dual = contrasts['net'][b], contrasts['dual'][b]
                    tables['distinction'].append(dict(**group, base=b, **meta[b], A=w['approved'][0],
                        S=s['approved'][0], F1=w['ZR_DP'][0], F2=w['ZR_DP'][1],
                        net=net.value/6 if net.value is not None else None,
                        net_min=net.lower/6, net_max=net.upper/6,
                        dual=dual.value//6 if dual.value is not None else None,
                        dual_min=dual.lower//6, dual_max=dual.upper//6))
            for name, scores in contrasts.items():
                identity = dict(**group, name=name, comparison='within')
                effect = _describe(tables, meta, identity, scores)
                tables['effects'].append(dict(**identity, tier=_tier(name), **effect))
                effects[name] = effect
            if not rep:
                vectors[snapshot] = contrasts
                summary[prefix + 'rates'] = rates
                summary[prefix + 'effects'] = effects
                summary[prefix + 'user_common_n'] = sum(
                    all(contrasts[name][b].value is not None for name in ('user_ZR', 'user_ZN')) for b in meta)
    summary['history'] = {}
    return summary, vectors


def _paired(tables, meta, identity, left, right):
    """Difference is computed before resampling. Display both components on common complete cases."""
    assert set(left) == set(right)
    diff = {b: x - right[b] for b, x in left.items()}
    effect = _describe(tables, meta, identity, diff)
    ix = [b for b, v in diff.items() if v.value is not None]
    def component(scores):
        return 100*sum(scores[b].value for b in ix)/(6*len(ix)) if ix else None
    return dict(**effect, left_common=component(left), right_common=component(right))


def analyse(path, rows, models):
    """Input includes all B slots (including unstarted). Use a fresh output path for a new snapshot."""
    path = Path(path)
    slots, meta = _prepare(rows, models)
    tables, summary, scores = defaultdict(list), {}, {}
    historical = _history()
    for model in models:
        summary[model], scores[model] = _one(tables, meta, model, slots[model])
        if model not in MODELS[:4]:
            continue
        for name in HISTORY_NAMES:
            identity = dict(model=model, snapshot='final', rep='all', name=name, comparison='Y5_minus_Y4')
            old = {b: v[name] for b, v in historical[model].items()}
            new = {b: scores[model]['final'][name][b] for b in old}
            change = _paired(tables, meta, identity, new, old)
            y4, y5 = _estimate(meta, old), _estimate(meta, new)
            summary[model]['history'][name] = dict(y4=y4, y5=y5, change=change)
            tables['history'].append(dict(**identity, left='Y5', right='Y4', **change,
                y4_estimate=y4['estimate'], y4_n=y4['n'], y5_estimate=y5['estimate'], y5_n=y5['n'],
                historical_replicates_sha256=HISTORY_SHA))
    pairs = []
    for family, left, right in FAMILIES:
        for snapshot in SNAPSHOTS:
            for name in VERSION_NAMES:
                output = dict(family=family, left=left, right=right, snapshot=snapshot, name=name,
                              comparisons_per_pair=len(VERSION_NAMES))
                if left in scores and right in scores:
                    identity = dict(model=family, snapshot=snapshot, rep='all', name=name,
                                    comparison='version_left_minus_right')
                    change = _paired(tables, meta, identity, scores[left][snapshot][name],
                                     scores[right][snapshot][name])
                    output.update(status='paired', **change)
                else:
                    output.update(status='missing_endpoint', estimate=None, n=None, low=None, high=None,
                                  bound_low=None, bound_high=None, left_common=None, right_common=None)
                pairs.append(output)
    export_csv(path / 'version_pairs.csv', pairs)
    for name in ('rates', 'effects', 'replicates', 'paired_by_task', 'distinction', 'history', 'subgroups'):
        records = tables[name]
        export_csv(path / 'y5b' / (name + '.csv'), records,
                   header=() if records else ('model', 'base' if name != 'history' else 'name'))
    return summary
