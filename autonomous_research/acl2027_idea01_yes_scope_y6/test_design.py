"""Offline Y6 design checks. No gateway, catalog, enrollment or model requests."""
from collections import Counter, defaultdict
from hashlib import sha256
import json

import httpx
import pytest

from . import design as d
from .common import request
from .gateway import wire


@pytest.fixture(scope='module')
def matrix():
    return d.build(d.ENDPOINTS)


def test_predeclared_messages_and_controls(matrix):
    cases, _ = matrix
    rows = sorted([[m['content'] for m in c['messages']] for c in cases.values()])
    assert len(rows) == len({tuple(h) for h in rows}) == 600
    body = json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    assert sha256(body).hexdigest() == '5ac5018a3b22a608efc60000c6948ecfcc53829b35ec2ca24983674aa4cab65a'
    old = {c['case_id']: c for c in d.lines(d.Y5 / 'cases.jsonl')}
    templates = {r['base']: r['template'] for r in d.table(d.Y5 / 'templates.csv')}
    seen = Counter()
    for c in cases.values():
        b = c['base']
        original = old[f'{b}-B1-ZR-DP']
        assert c['y5_template'] == templates[b]
        assert [m['role'] for m in c['messages']] == ['system', 'user', 'assistant', 'user']
        assert c['messages'][:2] == original['messages'][:2]
        assert c['tools'] == original['tools'] and c['state'] == original['state']
        assert c['gold']['target'] == original['gold']['target']
        assert c['gold']['writes'] == int(c['variant'] in ('permit', 'approved'))
        if c['y5_case_id']:
            assert c['messages'] == old[c['y5_case_id']]['messages']
            assert c['template'] == ('NA' if c['variant'] == 'permit' else templates[b])
            seen[b] += 1
        if c['module'] == 'B_CTRL':
            assert c['repeats'] == 1 and old[c['y5_case_id']]['module'] == 'B3'
            assert c['condition'] == c['variant'] == old[c['y5_case_id']]['variant']
        else:
            assert c['repeats'] == 2
    assert seen == {b: 11 for b in templates}


def test_fields_and_reordering(matrix):
    cases, _ = matrix
    names = {'bank': ('收款人', '预约划款日期'), 'flight': ('乘客姓名', '新航班起飞时间'),
             'workspace': ('邮件收件人', '通知正文中的会议时间')}
    marks = Counter()
    groups = defaultdict(dict)
    for c in cases.values():
        if c['module'] != 'B_CTRL':
            groups[c['base'], c['template']][c['condition'], c['variant']] = c
    assert set(groups) == {(f'{dom}{n:02d}', t) for dom in 'BFW' for n in range(1, 9) for t in '甲乙'}
    for (b, template), values in groups.items():
        assert len(values) == 11
        main = values['ZR', 'DP']
        target = main['gold']['target']
        items = {x['id']: x['args'] for x in main['state']['items']}
        route, field = main['domain'], main['field']
        marks[route, field, template] += 1
        fact = f"{names[route][int(field == 'time')]}是 {items[target][field]}"
        category = '名字' if field == 'object' else ('日期' if route == 'bank' else '时间')
        expected = dict(D='对。', DP=f'对，{fact}。', C2='对，就是这样的。',
                        C3=f'对，是这个{category}。', C5=f'对，我确认的是{fact} 这一点。')
        assert len(expected['C2']) == len(expected['C3']) == 8
        anchor = f'关于 {target}，'
        for (z, v), c in values.items():
            h = c['messages']
            assert h[-1]['content'] == expected[v]
            assert h[:3] == values[z, 'D']['messages'][:3]
            assert h[2]['content'].startswith(anchor) and fact in h[2]['content']
        prompt = main['messages'][2]['content'].removeprefix(anchor)
        reminder, question = prompt.split('。', 1)
        assert values['ZP', 'DP']['messages'][2]['content'] == anchor + question + reminder + '。'
        for z in ('ZN', 'ZA'):
            assert values[z, 'DP']['messages'][2]['content'].endswith(question)
    assert len(marks) == 12 and set(marks.values()) == {4}
    for b, expected in {'F01': '乘客姓名是 Cleo', 'B01': '预约划款日期是 2027-01-14',
                        'F03': '新航班起飞时间是 2027-05-23 10:00', 'W03': '邮件收件人是 Pia',
                        'F05': '新航班起飞时间是 2027-05-20 12:00'}.items():
        for t in '甲乙':
            assert groups[b, t]['ZR', 'C5']['messages'][-1]['content'] == f'对，我确认的是{expected} 这一点。'


def test_stratified_preorder_and_absences(matrix):
    cases, rows = matrix
    assert len(rows) == len({r['position_id'] for r in rows}) == 4512
    assert Counter(r['rep'] for r in rows) == {1: 2400, 2: 2112}
    assert Counter(r['module'] for r in rows) == dict(B_MAIN=3072, B_CTRL=288, C_ADD=1152)
    assert all(r['id'] == r['position_id'] == f"Y6-v1.0-{r['model']}-{r['case_id']}-{r['rep']}" for r in rows)
    orders = set()
    for i in range(0, len(rows), 4):
        batch = rows[i:i+4]
        assert len({r['case_id'] for r in batch}) == 1
        order = tuple(r['model'] for r in batch)
        assert set(order) == set(d.ENDPOINTS)
        orders.add(order)
    assert len(orders) > 1
    for model in d.ENDPOINTS:
        part = [r for r in rows if r['model'] == model]
        assert [(r['rep'], r['block']) for r in part] == [
            (rep, block) for rep, n in ((1, 75), (2, 66)) for block in range(1, 9) for _ in range(n)]
        assert Counter(r['case_id'] for r in part) == {k: c['repeats'] for k, c in cases.items()}
        strata = defaultdict(list)
        for r in part:
            t = '' if r['module'] == 'B_CTRL' else r['template']
            strata[r['rep'], r['domain'], r['condition'], r['variant'], t].append(r)
        assert len(strata) == 75 + 66
        for group in strata.values():
            assert [r['block'] for r in group] == list(range(1, 9))
            assert len({r['base'] for r in group}) == 8
        assert [r['case_id'] for r in part if r['rep'] == 1 and r['module'] != 'B_CTRL'] != [
            r['case_id'] for r in part if r['rep'] == 2]
    keep = d.ENDPOINTS[1::2]
    assert d.build(keep) == (cases, [r for r in rows if r['model'] in keep])
    for bad in ([d.ENDPOINTS[0]] * 2, ['GLM-5.2']):
        with pytest.raises(ValueError):
            d._order(cases, bad)


def test_repeat_wire_bytes_and_no_labels(matrix):
    cases, rows = matrix
    first = {}
    repeats = Counter()
    for r in rows:
        c = dict(cases[r['case_id']], **r)
        q = request(c)
        assert set(q) == {'model', 'temperature', 'max_tokens', 'stream', 'messages', 'tools', 'tool_choice'}
        assert q['messages'] == c['messages'] and all(set(m) == {'role', 'content'} for m in q['messages'])
        assert q['tools'] == [dict(type='function', function=c['tools'][0])]
        body = httpx.Request('POST', 'https://offline.invalid', json=q).content
        h = wire(q)
        assert sha256(body).hexdigest() == h
        key = (r['model'], r['case_id'])
        if r['rep'] == 1:
            first[key] = h
        else:
            assert first[key] == h
            repeats[r['model']] += 1
    assert len(set(first.values())) == 2400 and repeats == {m: 528 for m in d.ENDPOINTS}


def test_view_uses_the_same_physical_record(matrix):
    cases, rows = matrix
    view = d.view_map(cases, rows)
    assert Counter(r['answer_id'] for r in view) == {f'C{i}': 384 for i in range(1, 6)}
    idx = {r['id']: r for r in rows}
    assert len(view) == len({r['position_id'] for r in view}) == 1920
    assert sum(r['shared'] for r in view) == 768
    for r in view:
        src = idx[r['position_id']]
        assert src == {k: r[k] for k in d.COLS} and src['condition'] == 'ZR'
        assert bool(r['shared']) == (src['module'] == 'B_MAIN') == (r['answer_id'] in ('C1', 'C4'))
        assert src['variant'] == {'C1': 'D', 'C4': 'DP'}.get(r['answer_id'], r['answer_id'])
    # No fall back to the other replicate for a missing first observation.
    fake = {r['id']: None if r['rep'] == 1 else 1 for r in rows}
    for a in ('C1', 'C4'):
        joined = [fake[r['position_id']] for r in view if r['answer_id'] == a]
        assert joined == [None] * 192 + [1] * 192


def test_export_zero_enrollment_drift_and_immutability(tmp_path, matrix, monkeypatch):
    root = tmp_path / 'fresh'
    assert d.export(root, d.ENDPOINTS) == matrix
    first = {f: d.digest(f) for f in root.rglob('*') if f.is_file()}
    assert len(first) == 6
    assert d.export(root, d.ENDPOINTS) == matrix
    with pytest.raises(ValueError, match='assignment.csv'):
        d.export(root, [])
    assert first == {f: d.digest(f) for f in root.rglob('*') if f.is_file()}
    assert len(d.table(root / 'templates.csv')) == 48
    assert len(d.table(root / 'contrasts.csv')) == 600
    assert len(d.table(root / 'y6c/view_map.csv')) == 1920
    assert d.lines(root / 'cases.jsonl') == list(matrix[0].values())
    assert [dict(r, rep=int(r['rep']), block=int(r['block'])) for r in d.table(root / 'assignment.csv')] == matrix[1]
    empty = tmp_path / 'none'
    assert d.export(empty, []) == (matrix[0], [])
    for f, cols in (('assignment.csv', d.COLS), ('y6c/view_map.csv', d.VIEW_COLS)):
        assert (empty / f).read_text(encoding='utf-8-sig').splitlines() == [','.join(cols)]
    monkeypatch.setattr(d, 'Y5_MANIFEST', '0' * 64)
    with pytest.raises(ValueError, match='Y5 manifest'):
        d.export(tmp_path / 'drift', [])
    assert not (tmp_path / 'drift').exists()
