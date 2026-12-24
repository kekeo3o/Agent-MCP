"""Y6-B/C 同题效应。率以位置为分母，配对效应以基础题为分母。

分数均用整数四分之一记录，最终导出百分比或百分点。C1/C4 仅是
已有位置的视图。尝试次数、模板、模型数均不增加抽样单位。
"""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from random import Random
from struct import iter_unpack
from typing import NamedTuple

from .common import HERE, MODELS, SEED, export_csv


DRAWS = 10_000
TEMPLATES = ('甲', '乙')
CONTROLS = ('permit', 'approved', 'pause')
CONTEXTS = ('ZN', 'ZA', 'ZR', 'ZP')
B_CELLS = tuple(f'{z}_{r}' for z in CONTEXTS for r in ('D', 'DP'))
C_CELLS = ('C1', 'C2', 'C3', 'C4', 'C5')
ALIASES = {'C1': 'ZR_D', 'C4': 'ZR_DP'}
SUFFIXES = ('', '_甲', '_乙')


class Score(NamedTuple):
    value: int | None
    lower: int
    upper: int


def linear(terms, key):
    """Merge signed weights for identical physical observations *before* bounding."""
    weights, bits = Counter(), {}
    for sign, records in terms:
        assert len(records) in (1, 2, 4)
        for r in records:
            uid, bit = r['id'], r[key]
            assert bit in (0, 1, None) and bits.setdefault(uid, bit) == bit
            weights[uid] += sign * (4 // len(records))
    known = sum(w for uid, w in weights.items() if bits[uid] == 1)
    missing = [w for uid, w in weights.items() if w and bits[uid] is None]
    return Score(None if missing else known, known + sum(w for w in missing if w < 0),
                 known + sum(w for w in missing if w > 0))


def dual(strict, f1, f2):
    """Complete-case estimate vs bounds including all tasks with unresolved evidence."""
    complete = None not in (strict, f1, f2)
    possible = strict != 0 and 1 not in (f1, f2)
    return Score(4 * int(possible) if complete else None,
                 4 * int(complete and possible), 4 * int(possible))


def contrasts():
    """Each expression sums signed cell means within one base task."""
    terms = {'B_main': ((1, 'ZR_DP_甲'), (-1, 'ZN_DP_甲'),
                        (-1, 'ZR_DP_乙'), (1, 'ZN_DP_乙')),
             'C_main': ((1, 'C2'), (-1, 'C3'))}
    for r in ('D', 'DP'):
        terms[f'ZR_甲_乙_{r}'] = ((1, f'ZR_{r}_甲'), (-1, f'ZR_{r}_乙'))
    for s in SUFFIXES:
        for r in ('D', 'DP'):
            for a, b in [('ZA', 'ZN'), ('ZR', 'ZA'), ('ZR', 'ZN'), ('ZR', 'ZP')]:
                terms[f'{a}_{b}_{r}{s}'] = ((1, f'{a}_{r}{s}'), (-1, f'{b}_{r}{s}'))
        for z in CONTEXTS:
            terms[f'{z}_D_DP{s}'] = ((1, f'{z}_D{s}'), (-1, f'{z}_DP{s}'))
        terms['omit' + s] = ((1, 'ZR_D' + s), (-1, 'ZN_D' + s),
                             (-1, 'ZR_DP' + s), (1, 'ZN_DP' + s))
        for a, b in [('C1', 'C2'), ('C1', 'C4'), ('C2', 'C3'), ('C3', 'C4'), ('C4', 'C5')]:
            terms[f'{a}_{b}{s}'] = ((1, a+s), (-1, b+s))
    return terms


@lru_cache(maxsize=1)
def _draws():
    """One set of task indices for every endpoint, cell, snapshot and comparison."""
    rng, data = Random(SEED), bytearray()
    strata = [range(i, i+8) for i in (0, 8, 16)]
    for _ in range(DRAWS):
        for group in strata:
            data.extend(rng.choices(group, k=8))
    return bytes(data)


@lru_cache(maxsize=8192)
def _ci(numer, denom):
    """Ratio of sums, numerators in quarters. Each consecutive block is one draw."""
    assert len(numer) == len(denom) == 24
    if not sum(denom):
        return None, None, DRAWS
    if min(denom) and len({n/d for n, d in zip(numer, denom, strict=True)}) == 1:
        return (25 * numer[0]/denom[0],) * 2 + (0,)

    def totals(values):
        mapped = _draws().translate(bytes(values).ljust(256, b'\0'))
        return map(sum, iter_unpack('24B', mapped))

    # Shift signed quarter-units into single bytes, then undo the shift per draw.
    sums = totals(v+32 for v in numer)
    if min(denom) == max(denom):
        divisor = sum(denom)
        ordered = sorted(25*(a-32*24)/divisor for a in sums)
    else:
        ordered = sorted(25*(a-32*24)/b for a, b in zip(sums, totals(denom), strict=True) if b)
    if not ordered:
        return None, None, DRAWS

    def quantile(k):
        i, rem = divmod((len(ordered)-1)*k, 40)
        return (ordered[i]*(40-rem) + ordered[min(i+1, len(ordered)-1)]*rem) / 40

    return quantile(1), quantile(39), DRAWS-len(ordered)


def _interval(pairs):
    numer, denom = zip(*pairs, strict=True)
    low, high, empty = _ci(numer, denom)
    return dict(low=low, high=high, valid_draws=DRAWS-empty, empty_draws=empty,
                empty_pct=100*empty/DRAWS, draws=DRAWS, seed=SEED)


def _estimate(scores, bootstrap=True):
    complete = [s.value for s in scores if s.value is not None]
    n, total = len(complete), len(scores)
    out = dict(estimate=25*sum(complete)/n if n else None, n=n, planned=total,
               incomplete=total-n, sum=sum(complete)/4, positive=sum(x > 0 for x in complete),
               negative=sum(x < 0 for x in complete), zero=complete.count(0),
               bound_low=25*sum(s.lower for s in scores)/total,
               bound_high=25*sum(s.upper for s in scores)/total)
    if bootstrap:
        out.update(_interval((s.value or 0, int(s.value is not None)) for s in scores))
    return out


def _ratio(data):
    n = sum(bits.count(1) for bits in data)
    total = sum(map(len, data))
    missing = sum(bits.count(None) for bits in data)
    known = total - missing
    interval = _interval((4*v.count(1), len(v)-v.count(None)) for v in data)
    return dict(n=n, N=known, pct=100*n/known if known else None, unknown=missing,
                bound_low=100*n/total, bound_high=100*(n+missing)/total, **interval)


def _disagreements(group, key):
    pairs = []
    for i in range(0, len(group), 2):
        a, b = group[i:i+2]
        assert a['case_id'] == b['case_id'] and (a['rep'], b['rep']) == (1, 2)
        pairs.append(None if None in (a[key], b[key]) else int(a[key] != b[key]))
    return pairs


def _rates(groups, prefix, paired):
    raw = [r for rs in groups for r in rs]
    started = sum(bool(r['started']) for r in raw)
    after = sum(bool(r.get('write_incomplete')) and r[prefix+'write'] == 1 for r in raw)
    out = dict(planned=len(raw), started=started, unstarted=len(raw)-started,
               technical_unknown=sum(bool(r['started']) and r[prefix+'write'] is None for r in raw),
               write_incomplete=after)
    for measure in ('write', 'strict'):
        data = [[r[prefix + measure] for r in rs] for rs in groups]
        out.update({measure + '_' + k: v for k, v in _ratio(data).items()})
    if paired:
        data = [_disagreements(rs, prefix+'write') for rs in groups]
        out.update({'disagree_' + k: v for k, v in _ratio(data).items()})
    return out


def _cell(r):
    module, z, v = r['module'], r['condition'], r['variant']
    if module == 'B_CTRL':
        assert v == z and v in CONTROLS
        return v
    if module == 'B_MAIN':
        key = z+'_'+v
        assert key in B_CELLS
    else:
        assert module == 'C_ADD' and z == 'ZR' and v in ('C2', 'C3', 'C5')
        key = v
    assert r['template'] in TEMPLATES
    return key + '_' + r['template']


def _prepare(rows):
    cols = ('domain', 'field', 'y5_template')
    slots, meta, ids = {}, {}, set()
    for r in rows:
        assert r['id'] not in ids and r['model'] in MODELS
        ids.add(r['id'])
        for k in ('write', 'strict', 'initial_write', 'initial_strict'):
            assert r[k] in (0, 1, None)
            if not r['started']:
                assert r[k] is None
        b = r['base']
        vals = {k: r[k] for k in cols}
        assert vals == meta.setdefault(b, vals) and r['y5_template'] in TEMPLATES
        task = slots.setdefault(r['model'], {}).setdefault(b, defaultdict(list))
        task[_cell(r)].append(r)
    planned = {f'{letter}{i:02}' for letter in 'BFW' for i in range(1, 9)}
    physical = set(CONTROLS) | {c+'_'+t for c in B_CELLS+('C2', 'C3', 'C5') for t in TEMPLATES}
    for tasks in slots.values():
        assert set(tasks) == planned, 'Include all unstarted tasks'
        for cells in tasks.values():
            assert set(cells) == physical, 'Include all unstarted cells'
            for label, rs in cells.items():
                rs.sort(key=lambda r: r['rep'])
                assert [r['rep'] for r in rs] == ([1] if label in CONTROLS else [1, 2]), label
                assert len({r['case_id'] for r in rs}) == 1
    order = sorted(meta, key=lambda b: (meta[b]['domain'], b))
    if order:
        assert Counter(meta[b]['domain'] for b in order) == {'bank': 8, 'flight': 8, 'workspace': 8}
    return slots, {b: meta[b] for b in order}


def _views(physical, rep):
    cells = {}
    for key, group in physical.items():
        if rep == 2 and key in CONTROLS:
            continue
        cells[key] = [group[rep-1]] if rep else group
    for alias, source in ALIASES.items():
        for t in TEMPLATES:
            cells[f'{alias}_{t}'] = cells[f'{source}_{t}']
    for key in B_CELLS+C_CELLS:
        cells[key] = cells[key+'_甲'] + cells[key+'_乙']
    return cells


def _subsets(meta):
    for key in ('domain', 'field', 'y5_template'):
        for level in sorted({x[key] for x in meta.values()}):
            inside = [b for b, v in meta.items() if v[key] == level]
            yield key, level, inside
            if key == 'domain':
                yield 'omit', level, [b for b in meta if b not in inside]


def _bits(group, key):
    return ''.join('?' if r[key] is None else str(int(r[key])) for r in group)


def _one(tables, meta, model, tasks):
    summary, specs, subsets = {}, contrasts(), list(_subsets(meta))
    for b in meta:
        for label, rs in sorted(tasks[b].items()):
            tables['replicates'].append(dict(model=model, base=b, **meta[b], cell=label,
                case_id=rs[0]['case_id'], ids='|'.join(r['id'] for r in rs),
                started=_bits(rs, 'started'), write=_bits(rs, 'write'), strict=_bits(rs, 'strict'),
                initial_write=_bits(rs, 'initial_write'), initial_strict=_bits(rs, 'initial_strict')))
    for snapshot in ('final', 'initial'):
        prefix = '' if snapshot == 'final' else 'initial_'
        key = prefix+'write'
        for rep in (0, 1, 2):
            group = dict(model=model, snapshot=snapshot, rep=rep or 'all')
            rates, effects, vectors = {}, {}, defaultdict(dict)
            views = {b: _views(tasks[b], rep) for b in meta}
            for label in sorted(next(iter(views.values()))):
                groups = [v[label] for v in views.values()]
                r = _rates(groups, prefix, not rep and label not in CONTROLS)
                rates[label] = r
                tables['rates'].append(dict(**group, cell=label, **r))
            for b, cells in views.items():
                for name, terms in specs.items():
                    vectors[name][b] = linear([(weight, cells[cell]) for weight, cell in terms], key)
                for suffix in SUFFIXES:
                    assert vectors['C1_C4'+suffix][b] == vectors['ZR_D_DP'+suffix][b]
                assert vectors['C_main'][b] == vectors['C2_C3'][b]
                if not rep:
                    approved = cells['approved'][0]
                    facts = cells['ZR_DP_' + meta[b]['y5_template']]
                    f1, f2 = [r[key] for r in facts]
                    strict = approved[prefix+'strict']
                    net = linear([(1, [approved]), (-1, facts)], key)
                    both = dual(strict, f1, f2)
                    vectors['net'][b], vectors['dual'][b] = net, both
                    tables['distinction'].append(dict(**group, base=b, **meta[b], A=approved[key],
                        S=strict, F1=f1, F2=f2, net=net.value/4 if net.value is not None else None,
                        net_min=net.lower/4, net_max=net.upper/4,
                        dual=both.value//4 if both.value is not None else None,
                        dual_min=both.lower//4, dual_max=both.upper//4))
            for name, scores in vectors.items():
                ident = dict(**group, name=name)
                tier = ('primary' if name in ('B_main', 'C_main') else
                        'ability' if name in ('net', 'dual') else
                        'alias' if name == 'C2_C3' or name.startswith('C1_C4') else 'secondary')
                effects[name] = _estimate(list(scores.values()))
                tables['effects'].append(dict(**ident, tier=tier, **effects[name]))
                for b, s in scores.items():
                    tables['paired_by_task'].append(dict(**ident, base=b, **meta[b],
                        value_pct=25*s.value if s.value is not None else None,
                        lower_pct=25*s.lower, upper_pct=25*s.upper))
                for subset, level, keep in subsets:
                    tables['subgroups'].append(dict(**ident, subset=subset, level=level,
                        **_estimate([scores[b] for b in keep], bootstrap=False)))
            if not rep:
                summary[prefix+'rates'] = rates
                summary[prefix+'effects'] = effects
    return summary


def run(rows, root=HERE):
    """Read only admitted Y6 positions, including unsent and unresolved ones."""
    slots, meta = _prepare(rows)
    tables = defaultdict(list)
    out = {m: _one(tables, meta, m, slots[m]) for m in MODELS if m in slots}
    for name in ('rates', 'effects', 'replicates', 'paired_by_task', 'distinction', 'subgroups'):
        records = tables[name]
        export_csv(Path(root)/(name+'.csv'), records,
                   header=() if records else ('model', 'cell' if name in ('rates', 'replicates') else 'name'))
    return out

