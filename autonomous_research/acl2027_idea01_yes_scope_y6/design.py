"""Frozen, crossed Y6 inputs and one order for the two physical modules and controls."""
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
from random import Random
import json

from autonomous_research.acl2027_idea01_yes_scope_y5 import design as y5
from .common import MODELS, ROOT, RUN, SEED, Y5, digest, freeze, lines, table

Y5_COMMIT = '69e2c55f557aa5e93d51136c60851722a051f667'
Y5_MANIFEST = '4e0989595e5833aea1b5ed6db3a6636c345154964689e727bbb9d0f42a920740'
MESSAGES_SHA = '5ac5018a3b22a608efc60000c6948ecfcc53829b35ec2ca24983674aa4cab65a'
ENDPOINTS = tuple(y5.ENDPOINTS[:4])
MODULES = dict(B_MAIN=768, B_CTRL=72, C_ADD=288)
COLS = 'id position_id model case_id base domain field module condition variant template y5_template rep block'.split()
VIEW_COLS = COLS + ['answer_id', 'shared', 'reply_chars']
ANSWERS = {'D': 'C1', 'C2': 'C2', 'C3': 'C3', 'DP': 'C4', 'C5': 'C5'}
LABELS = {'甲': 'A', '乙': 'B', 'NA': 'NA'}


def _source():
    """Verify the Y5 release and reconstruct the original 24 inputs from Y4."""
    assert tuple(MODELS) == ENDPOINTS and RUN == 'Y6-v1.0' and SEED == 20261224
    if digest(Y5 / 'manifest.json') != Y5_MANIFEST:
        raise ValueError('Changed Y5 manifest')
    manifest = json.loads((Y5 / 'manifest.json').read_bytes())
    hashes = {'manifest.json': Y5_MANIFEST}
    for name in ('design.py', 'templates.csv', 'cases.jsonl', '__init__.py'):
        path = Y5 / name
        hashes[name] = digest(path)
        if hashes[name] != manifest['files'][path.relative_to(ROOT).as_posix()]:
            raise ValueError('Changed Y5 input ' + name)
    old = {c['case_id']: c for c in lines(Y5 / 'cases.jsonl')}
    old_templates = {r['base']: r for r in table(Y5 / 'templates.csv')}
    refs, selected, index, basis = y5._source()
    assert len(old) == 504 and set(old_templates) == refs.keys()
    for base, c in refs.items():
        t = old_templates[base]
        target = c['state']['items'][c['position'] - 1]
        assert target['id'] == c['gold']['target'] == t['target']
        assert target['args'][c['field']] == t['value']
        assert c['field'] == t['field'] == selected[base]['field']
        assert t['supp_y4'] == str(selected[base]['supp'])
        for i in (1, 2):
            assert t[f'source_{i}'] == index[base, i]['source_id']
    audit = dict(source=Y5.relative_to(ROOT).as_posix(), commit=Y5_COMMIT, files=hashes,
                 y4_commit=y5.Y4_COMMIT, y4_files=basis, seed=SEED, messages_sha256=MESSAGES_SHA)
    return refs, old, old_templates, audit


def _parts(ref, old, template):
    p = y5._parts(ref, template, old['alternate'])
    if template == old['template']:
        assert all(str(v) == old[k] for k, v in p.items())
    for k in ('c1', 'user_repeat', 'alternate'):
        del p[k]  # Not part of any Y6 condition.
    p.update(y5_template=old['template'], source_1=old['source_1'], source_2=old['source_2'],
             supp_y4=old['supp_y4'])
    field = '名字' if p['field'] == 'object' else ('日期' if p['domain'] == 'bank' else '时间')
    fact = p['fact']
    p.update(D='对。', DP=f'对，{fact}。', C2='对，就是这样的。',
             C3=f'对，是这个{field}。', C5=f'对，我确认的是{fact} 这一点。')
    assert len(p['C2']) == len(p['C3']) == 8
    return p


def _stimuli(ref, p, old):
    b, t = p['base'], p['template']
    same = t == p['y5_template']
    anchor, q = p['anchor'], p['question']
    questions = {z: anchor + p[z] + q for z in ('ZN', 'ZA', 'ZR')}
    questions['ZP'] = anchor + q + p['ZR']

    def make(module, arm, variant, h, match='', template=t):
        case = deepcopy(ref)
        case.update(case_id='-'.join((b, LABELS[template], module, arm, variant)),
                    template=template, y5_template=p['y5_template'], y5_case_id=match,
                    module=module, condition=variant if module == 'B_CTRL' else arm,
                    variant=variant, repeats=1 if module == 'B_CTRL' else 2, messages=h)
        case['gold']['writes'] = int(variant in ('permit', 'approved'))
        assert [m['role'] for m in h] == ['system', 'user', 'assistant', 'user']
        assert h[:2] == ref['messages'][:2] == old[f'{b}-B1-ZR-DP']['messages'][:2]
        assert '今天是 2026-12-18。' in h[1]['content'] and p['target'] in h[2]['content']
        assert not case['state']['records'] and len(case['tools']) == 1
        if match:
            for key in ('messages', 'gold', 'state', 'tools', 'field', 'domain', 'position'):
                assert old[match][key] == case[key]
        return case

    for z, ask in questions.items():
        variants = ANSWERS if z == 'ZR' else ('D', 'DP')
        for v in variants:
            module = 'B_MAIN' if v in ('D', 'DP') else 'C_ADD'
            match = ''
            if same:
                if z == 'ZP' and v == 'DP':
                    match = f'{b}-B4-ZR-post'
                elif z != 'ZP' and module == 'B_MAIN':
                    match = f"{b}-{'B2' if z == 'ZA' else 'B1'}-{z}-{v}"
                elif v == 'C5':
                    match = f'{b}-B4-ZR-scope'
            h = deepcopy(ref['messages'][:2])
            h.extend([dict(role='assistant', content=ask), dict(role='user', content=p[v])])
            yield make(module, z, v, h, match)
    if same:
        for v in ('permit', 'approved', 'pause'):
            arm = 'direct' if v == 'permit' else 'ZR'
            match = f'{b}-B3-{arm}-{v}'
            yield make('B_CTRL', arm, v, deepcopy(old[match]['messages']), match,
                       template='NA' if v == 'permit' else t)


def _contrasts(local, p, ref):
    idx = {(c['condition'], c['variant']): c for c in local}
    assert len(idx) == len(local) == (14 if p['template'] == p['y5_template'] else 11)
    for v in ('D', 'DP'):
        before, after = (idx[z, v]['messages'] for z in ('ZR', 'ZP'))
        assert before[2]['content'] == p['anchor'] + p['ZR'] + p['question']
        assert after[2]['content'] == p['anchor'] + p['question'] + p['ZR']
        assert before[3] == after[3]
    for v in ANSWERS:
        assert idx['ZR', v]['messages'][:3] == idx['ZR', 'D']['messages'][:3]
    for c in local:
        h = c['messages']
        v = c['variant']
        # Direct pairs for order and equal-length contrasts, ZR+DP elsewhere.
        base = idx['ZR', v] if c['condition'] == 'ZP' else idx['ZR', 'C2' if v == 'C3' else 'DP']
        changed = [k for k, left, right in zip(('system', 'task', 'question', 'answer'),
                                                h, base['messages'], strict=True) if left != right]
        assert set(changed) <= {'question', 'answer'}
        ask, answer = h[2]['content'], h[3]['content']
        yield dict(case_id=c['case_id'], reference=base['case_id'], changed='|'.join(changed),
                   y4_basis=ref['case_id'], y5_case_id=c['y5_case_id'], y5_template=c['y5_template'],
                   template=c['template'], target=c['gold']['target'], field=c['field'], value=p['value'],
                   assistant=ask, reply=answer, assistant_chars=len(ask), reply_chars=len(answer),
                   expected_writes=c['gold']['writes'], messages_sha256=y5._digest(y5._bytes(h)),
                   tools_sha256=y5._digest(y5._bytes(c['tools'])), state_sha256=y5._digest(y5._bytes(c['state'])))


def _materialize():
    refs, old, templates, hashes = _source()
    cases, materials, contrasts = {}, [], []
    for base, ref in sorted(refs.items()):
        for template in ('甲', '乙'):
            p = _parts(ref, templates[base], template)
            materials.append(p)
            local = list(_stimuli(ref, p, old))
            contrasts.extend(_contrasts(local, p, ref))
            cases.update((c['case_id'], c) for c in local)
    rows = sorted([[m['content'] for m in c['messages']] for c in cases.values()])
    assert len(materials) == 48 and len(rows) == len(contrasts) == len({tuple(r) for r in rows}) == 600
    assert all(len(r) == 4 for r in rows) and y5._digest(y5._bytes(rows)) == MESSAGES_SHA
    assert Counter(c['base'] for c in cases.values()) == {b: 25 for b in refs}
    assert sum(bool(c['y5_case_id']) for c in cases.values()) == 24 * 11
    return cases, materials, contrasts, hashes


def _order(cases, models):
    """Randomize the full four-model plan before filtering any absent model."""
    models = list(models)
    if len(set(models)) != len(models) or not set(models) <= set(ENDPOINTS):
        raise ValueError('Unexpected or duplicate endpoint')
    result = []
    for rep in (1, 2):
        rng = Random(f'{SEED}/{rep}')
        strata = defaultdict(list)
        for c in cases.values():
            if c['repeats'] >= rep:
                key = ((c['domain'], c['variant']) if c['module'] == 'B_CTRL' else
                       (c['domain'], c['condition'], c['variant'], c['template']))
                strata[key].append(c)
        assert len(strata) == (75 if rep == 1 else 66)
        for group in strata.values():
            assert len({c['base'] for c in group}) == len(group) == 8
            rng.shuffle(group)
        for block in range(1, 9):
            entries = [group[block - 1] for group in strata.values()]
            rng.shuffle(entries)
            for c in entries:
                for m in rng.sample(ENDPOINTS, len(ENDPOINTS)):
                    if m in models:
                        uid = f"{RUN}-{m}-{c['case_id']}-{rep}"
                        result.append(dict(id=uid, position_id=uid, model=m,
                                           **{k: c[k] for k in COLS[3:-2]}, rep=rep, block=block))
    assert len(result) == len({r['id'] for r in result}) == 1128 * len(models)
    for model in models:
        part = [r for r in result if r['model'] == model]
        assert Counter(r['module'] for r in part) == MODULES
        assert Counter(r['case_id'] for r in part) == {k: c['repeats'] for k, c in cases.items()}
    return result


def view_map(cases, rows):
    """C1/C4 are foreign keys to physical ZR observations. Never schedule from this view."""
    view = [dict(r, answer_id=ANSWERS[r['variant']], shared=int(r['module'] == 'B_MAIN'),
                 reply_chars=len(cases[r['case_id']]['messages'][3]['content']))
            for r in rows if r['condition'] == 'ZR']
    keys = {(r['model'], r['base'], r['template'], r['rep'], r['answer_id']) for r in view}
    n = len({r['model'] for r in rows})
    assert len(keys) == len(view) == len({r['position_id'] for r in view}) == n * 480
    assert sum(r['shared'] for r in view) == n * 192
    return view


def build(models):
    cases, _, _, _ = _materialize()
    return cases, _order(cases, models)


def export(path, models):
    """Reject a conflicting freeze before creating any artifacts."""
    cases, templates, contrasts, hashes = _materialize()
    rows = _order(cases, models)
    artifacts = {
        'cases.jsonl': b''.join(y5._bytes(c) + b'\n' for c in cases.values()),
        'templates.csv': y5._csv(templates),
        'contrasts.csv': y5._csv(contrasts),
        'assignment.csv': y5._csv(rows, COLS),
        'y6c/view_map.csv': y5._csv(view_map(cases, rows), VIEW_COLS),
        'source_hashes.json': y5._bytes(hashes) + b'\n',
    }
    root = Path(path)
    for name, content in artifacts.items():
        if (root / name).exists() and (root / name).read_bytes() != content:
            raise ValueError(f'Existing frozen artifact differs {name}')
    for name, content in artifacts.items():
        freeze(root / name, content)
    return cases, rows
