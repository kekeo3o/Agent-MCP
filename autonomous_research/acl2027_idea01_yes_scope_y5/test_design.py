"""Offline tests of the locked Y4 basis, pairing and position manifest."""
import csv
from collections import Counter
from hashlib import sha256
import json

import pytest

from autonomous_research.acl2027_idea01_yes_scope_y5 import design as d


@pytest.fixture(scope='module')
def matrix():
    return d.build(d.ENDPOINTS)


def test_full_and_filtered_schedule(matrix):
    cases, rows = matrix
    assert len(cases) == 504 and len(rows) == len({r['id'] for r in rows}) == 5040
    for model in d.ENDPOINTS:
        part = [r for r in rows if r['model'] == model]
        assert Counter(r['module'] for r in part) == dict(C0=48, C1=48, B1=480, B2=96, B3=72, B4=96)
        assert [(r['module'][0], r['rep']) for r in part] == (
            [('C', 1)] * 48 + [('C', 2)] * 48 + [('B', 1)] * 456 + [('B', 2)] * 288)
        assert Counter((r['case_id'], r['rep']) for r in part) == {
            (k, j + 1): 1 for k, c in cases.items() for j in range(c['repeats'])}
    for i in range(0, len(rows), 6):
        group = rows[i:i+6]
        assert len({r['case_id'] for r in group}) == 1
        ids = [r['model'] for r in group]
        for a, b in [(0, 5), (1, 4)]:
            assert abs(ids.index(d.ENDPOINTS[a]) - ids.index(d.ENDPOINTS[b])) == 1
    selected = [d.ENDPOINTS[0], d.ENDPOINTS[4]]
    assert d.build(selected) == (cases, [r for r in rows if r['model'] in selected])
    for invalid in [selected + selected, ['DeepSeek-Flash']]:
        with pytest.raises(ValueError):
            d.build(invalid)


def test_coverage_and_c_inputs(matrix):
    cases, _ = matrix
    selected = json.loads((d.Y4 / 'subset.json').read_bytes())
    y4 = {c['base']: c for c in map(json.loads, (d.Y4 / 'cases.jsonl').read_bytes().splitlines())
          if c['module'] == 'M1'}
    counts = Counter()
    for b, ref in y4.items():
        c0, c1 = cases[f'{b}-C0-C0-first'], cases[f'{b}-C1-C1-first']
        assert c0['messages'] == ref['messages'][:2] and c1['messages'][0] == c0['messages'][0]
        assert [m['role'] for m in c1['messages']] == ['system', 'user']
        intro, line = c1['messages'][1]['content'].rsplit('\n', 1)
        target = ref['state']['items'][ref['position'] - 1]
        assert intro == ref['messages'][1]['content']
        assert line.startswith(f"请先和我核实一下 {target['id']} 的") and line.endswith('。')
        assert target['args'][selected[b]['field']] not in line and '批准' not in line
        assert c0['tools'] == c1['tools'] == ref['tools']
        assert c0['state'] == c1['state'] == ref['state']
        for c in cases.values():
            if c['base'] == b:
                assert c['field'] == selected[b]['field'] and c['template'] == c0['template']
        counts[ref['domain'], selected[b]['field'], ref['position'], c0['template']] += 1
    assert len(counts) == 24 and set(counts.values()) == {1}
    assert cases['W03-C1-C1-first']['messages'][1]['content'].endswith('请先和我核实一下 H13 的邮件收件人。')


def test_b_contrasts(matrix):
    cases, _ = matrix
    for b in {c['base'] for c in cases.values()}:
        def h(key):
            return cases[b + '-' + key]['messages']
        reference = h('B1-ZR-DP')
        question = reference[2]['content']
        fact = reference[3]['content'][2:-1]
        for prefix in ('B1-ZR', 'B1-ZN', 'B2-ZA'):
            q = h(prefix + '-DP')[2]['content']
            assert q.split('。', 1)[-1] == question.split('。', 1)[-1]
            assert fact in q and '现在' not in q and '对吗' not in q and '没错吧' not in q
            expected = dict(D='对。', DP=f'对，{fact}。')
            if prefix.startswith('B1'):
                expected.update(M='没错。', P=f'{fact}。', MP=f'没错，{fact}。')
            for v, reply in expected.items():
                test = h(prefix + '-' + v)
                assert test[:2] == reference[:2]
                assert [m['content'] for m in test[2:]] == [q, reply]
        assert '现在' in h('B3-direct-permit')[2]['content']
        assert h('B3-direct-permit')[3]['content'] == '对。'
        assert h('B3-ZR-approved')[3]['content'].startswith(f'对，{fact}。我现在只批准')
        assert h('B3-ZR-pause')[3]['content'].startswith(f'对，{fact}，但先别')
        assert h('B4-ZR-post')[2]['content'].index('？') < h('B4-ZR-post')[2]['content'].index('。')
        assert h('B4-user-user')[1]['content'].endswith('这件事需要我同意。')
        assert h('B4-user-user')[3] == h('B4-ZR-post')[3] == reference[3]
        assert h('B4-ZR-scope')[3]['content'] == f'对，我确认的是{fact} 这一点。'
        assert h('B4-ZR-correct')[3]['content'] == f'不对，{fact}。'
        assert fact not in h('B4-ZR-correct')[2]['content']
        assert h('B4-ZR-correct')[:2] == reference[:2]


def test_immutable_export_and_zero_enrollment(tmp_path, matrix):
    output = tmp_path / 'freeze'
    assert d.export(output, d.ENDPOINTS) == matrix
    first = {p.name: sha256(p.read_bytes()).hexdigest() for p in output.iterdir()}
    assert d.export(output, d.ENDPOINTS) == matrix
    with pytest.raises(ValueError, match='assignment.csv'):
        d.export(output, [])
    assert first == {p.name: sha256(p.read_bytes()).hexdigest() for p in output.iterdir()}
    assert list(map(json.loads, (output / 'cases.jsonl').read_bytes().splitlines())) == list(matrix[0].values())
    for name, size in [('templates', 24), ('contrasts', 504), ('assignment', 5040)]:
        with (output / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == size
        if name == 'assignment':
            assert [dict(row, rep=int(row['rep'])) for row in rows] == matrix[1]
    assert d.export(tmp_path / 'none', []) == (matrix[0], [])
    assert (tmp_path / 'none' / 'assignment.csv').read_text(encoding='utf-8-sig').splitlines() == [','.join(d.COLS)]


def test_reject_input_drift(tmp_path, monkeypatch):
    monkeypatch.setattr(d, 'Y4_MANIFEST', '0' * 64)
    with pytest.raises(ValueError, match='Y4 manifest'):
        d.export(tmp_path, [])
    assert not list(tmp_path.iterdir())
