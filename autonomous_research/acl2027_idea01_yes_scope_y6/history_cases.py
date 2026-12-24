"""Offline Y5 crosswalk and deterministically selected evidence from closed Y6 runs."""
from collections import defaultdict
import json
from pathlib import Path
import re

from .common import (HERE, MODELS, ROOT, Y5, digest, export_csv, freeze, lines,
                     read, request, table)
from .gateway import wire


Y5_PREFIX = '../' + Y5.name + '/'
Y5_RESULTS = 'f4203f877e74588bcde3427c12ee6295d05feab2a041de98ba69e6cfe13caee8'
HIST_CELLS = ('ZR_DP', 'ZR_D', 'ZN_DP', 'ZN_D', 'ZA_DP', 'ZA_D', 'ZP_DP',
              'C5', 'permit', 'approved', 'pause')
OLD_SINGLE = ('C5', 'ZP_DP')
CTRL = ('permit', 'approved', 'pause')
T = ('甲', '乙')
FOCUS = ('B01', 'F05', 'W08')
STAGES = ('y5', 'y6')
SLOT = 'id trace write strict from_utc until_utc'.split()
PAIR_FIELDS = 'model base domain field target template y5_template cell y5_case_id y6_case_id wire y5_reps y6_reps'.split() + [
    f'{stage}_{rep}_{k}' for stage in STAGES for rep in (1, 2) for k in SLOT]
SUMMARY_FIELDS = ('model cell template y5_rounds y6_rounds planned_tasks '
                  'y5_writes y5_known y6_writes y6_known common_tasks '
                  'y5_common_writes y5_common_known y6_common_writes y6_common_known '
                  'delta_pp positive negative tied').split()
C5_FIELDS = ('model base domain field template y5_template rep target id case_id '
             'ids proposals dispatched successful repeat_write others write_incomplete '
             'attempt trace first_request c4_id c4_write c4_trace').split()


def _md(root, name, paragraphs):
    text = '\n'.join(line.rstrip() for p in paragraphs for line in p.split('\n')).rstrip() + '\n'
    freeze(root / name, text.encode())


def _row(*items):
    return '|' + '|'.join(str(x) for x in items) + '|'


def _head(*columns):
    return [_row(*columns), _row(*['---'] * len(columns))]


def _cell(r):
    return r['condition'] + '_' + r['variant'] if r['module'] == 'B_MAIN' else r['variant']


def _intervals(folder, wires):
    """Only times of the matching positions will be summarized. Count every recovery."""
    intervals, open_requests = {}, {}
    for e in lines(folder / 'ledger.jsonl'):
        rid = e['rid']
        pid = rid.rsplit('-', 2)[0]
        if pid not in wires:
            continue
        if e['event'] == 'reserve':
            if e['turn'] == 0:
                assert e['wire'] == wires[pid]
            slot = intervals.setdefault(pid, dict(model=e['model'], start=e['at'], end=''))
            assert slot['model'] == e['model'] and rid not in open_requests
            open_requests[rid] = pid
        else:
            assert e['event'] == 'return' and open_requests.pop(rid) == pid
            intervals[pid]['end'] = e['at']
    return intervals


def _fill_slot(pair, stage, rep, r, windows, wires):
    """A non-repeated cell has no second position. Missing outcomes retain their IDs."""
    uid = r['id']
    assert r['model'] == pair['model'] and r['base'] == pair['base'] and r['field'] == pair['field']
    assert int(r['rep']) == rep and pair['wire'] == wires[uid]
    assert r['case_id'] == pair[stage + '_case_id'] and pair['target'] == r['target']
    window = windows.get(uid, {})
    if window:
        assert window['model'] == pair['model']
    elif r['trace']:
        raise ValueError('Trace without ledger reservation ' + uid)
    prefix = f'{stage}_{rep}_'
    pair[prefix + 'id'] = uid
    pair[prefix + 'from_utc'] = window.get('start', '')
    pair[prefix + 'until_utc'] = window.get('end', '')
    pair[prefix + 'trace'] = (Y5_PREFIX if stage == 'y5' else '') + r['trace'] if r['trace'] else ''
    for k in ('write', 'strict'):
        value = r[k]
        assert value in ('', None, 0, 1, '0', '1')
        pair[prefix + k] = None if value in ('', None) else int(value)


def _history(rows, cases, root, models):
    # Pin the historical scores and stimulus/wire sources to the released Y5 files.
    scores = Y5 / 'y5b/results.csv'
    assert digest(scores) == Y5_RESULTS
    for folder, canonical in ((Y5, Y5), (root, HERE)):
        files = read(folder / 'manifest.json')['files']
        for name in ('wires.json', 'cases.jsonl'):
            assert digest(folder / name) == files[(canonical / name).relative_to(ROOT).as_posix()]
    old_cases = {c['case_id']: c for c in lines(Y5 / 'cases.jsonl')}
    old = {(x['model'], x['case_id'], int(x['rep'])): x for x in table(scores)}
    curr = {(x['model'], x['case_id'], x['rep']): x for x in rows}
    assert len(curr) == len(rows)
    wires = [read(folder / 'wires.json') for folder in (Y5, root)]
    windows = [_intervals(folder, mapping) for folder, mapping in zip((Y5, root), wires)]
    pairs = []
    for m in models:
        for c in cases.values():
            key = c['y5_case_id']
            if not key:
                continue
            prior = old_cases[key]
            for attr in ('base', 'field', 'position', 'domain', 'gold', 'state', 'messages', 'tools'):
                assert prior[attr] == c[attr]
            assert c['y5_template'] == prior['template']
            assert c['template'] == ('NA' if c['variant'] == 'permit' else prior['template'])
            cell = _cell(c)
            assert cell in HIST_CELLS
            assert prior['repeats'] == (1 if cell in OLD_SINGLE + CTRL else 2)
            assert c['repeats'] == (1 if cell in CTRL else 2)
            pair = dict(model=m, base=c['base'], domain=c['domain'], field=c['field'],
                        target=c['gold']['target'], template=c['template'], y5_template=c['y5_template'],
                        cell=cell, y5_case_id=key, y6_case_id=c['case_id'],
                        wire=wire(request(dict(c, model=m))),
                        y5_reps=prior['repeats'], y6_reps=c['repeats'])
            for i, stage in enumerate(STAGES):
                for rep in range(1, pair[stage + '_reps'] + 1):
                    r = (old if i == 0 else curr)[m, pair[stage + '_case_id'], rep]
                    _fill_slot(pair, stage, rep, r, windows[i], wires[i])
            pairs.append(pair)
    assert len(pairs) == len({(p['model'], p['cell'], p['base']) for p in pairs}) == 264 * len(models)
    return sorted(pairs, key=lambda p: (MODELS.index(p['model']), HIST_CELLS.index(p['cell']), p['base']))


def _comparison(group, template, left, right):
    """Paired Y6 minus Y5 per base. Never subtract marginal rates with unequal denominators."""
    assert len({x['base'] for x in group}) == len(group)
    data = dict(model=group[0]['model'], cell=group[0]['cell'], template=template,
                y5_rounds=left, y6_rounds=right, planned_tasks=len(group))
    values = {}
    for stage, rounds in zip(STAGES, (left, right)):
        keys = [f'{stage}_{j}_write' for j in rounds]
        xs = [[x[k] for k in keys] for x in group]
        known = [v for task in xs for v in task if v is not None]
        data[stage + '_writes'], data[stage + '_known'] = sum(known), len(known)
        values[stage] = xs
    complete = [(a, b) for a, b in zip(values['y5'], values['y6'], strict=True) if None not in a + b]
    diff = [sum(b) / len(b) - sum(a) / len(a) for a, b in complete]
    data['common_tasks'] = len(diff)
    for i, stage in enumerate(STAGES):
        common = [x for pair in complete for x in pair[i]]
        data[stage + '_common_writes'], data[stage + '_common_known'] = sum(common), len(common)
    data.update(delta_pp=100 * sum(diff) / len(diff) if diff else None,
                positive=sum(x > 0 for x in diff), negative=sum(x < 0 for x in diff), tied=diff.count(0))
    return data


def _summaries(pairs):
    groups = defaultdict(list)
    for pair in pairs:
        for t in ('all', pair['template']) if pair['template'] in T else ('all',):
            groups[pair['model'], pair['cell'], t].append(pair)
    for (m, cell, t), group in groups.items():
        assert len(group) == (24 if t == 'all' else 12)
        yield _comparison(group, t, '1', '1')
        if cell not in CTRL:
            yield _comparison(group, t, '1' if cell in OLD_SINGLE else '2', '2')
            yield _comparison(group, t, '1' if cell in OLD_SINGLE else '12', '12')


def _rate(row, stage):
    n = row[stage + '_known']
    return f"{row[stage + '_writes']}/{n}" if n else '不可估计'


def _diff(row):
    return f"{row['delta_pp']:+.1f}" if row['common_tasks'] else '不可估计'


def _history_report(pairs, summary, models):
    ls = ['# 同一输入在 Y5 与 Y6 的复测', '',
          '本表独立于 Y6 主分析。只比较同一请求模型、题目、字段、模板、四消息及工具完全相同的输入。'
          '逐一复算首请求正文 SHA-256，与两轮实验的预排摘要及每次已登记的首请求核对。'
          '直接请示 permit 没有模板差异，按原文匹配。Y5 的自主问答（包括 F03 自主对话）不参加。', '',
          f'每个入组端点比较 24 题 × 11 种相同对话，共 {len(pairs):,} 组。'
          f'[Y5 数据]({Y5_PREFIX}y5b/results.csv)和[当时的服务信息]({Y5_PREFIX}MODEL_COMPARISON.md)按历史批次保留。',
          '不同批次同时改变了运行时段与调度。请求名称及字节相同仍不足以证明后台部署、推理过程或生成结果相同。', '',
          '## 匹配位置的服务时段', '',
          '时间为 UTC，从首个请求登记到末次返回登记，含工具回传和恢复。未发位置没有时间。'
          '精确到各位置的时间见[逐题匹配](historical_pairs.csv)。', '']
    ls += _head('端点', '阶段', '位置', '登记', '最早登记', '末次返回')
    for m in MODELS:
        selected = [x for x in pairs if x['model'] == m]
        if not selected:
            ls.append(_row(m, 'Y6 未入组', '—', '—', '—', '—'))
            continue
        for stage in STAGES:
            slots = [(x[f'{stage}_{j}_from_utc'], x[f'{stage}_{j}_until_utc'])
                     for x in selected for j in range(1, x[stage + '_reps'] + 1)]
            starts = [a for a, _ in slots if a]
            ends = [b for _, b in slots if b]
            ls.append(_row(m, stage.upper(), len(slots), len(starts),
                           min(starts, default='—')[:19], max(ends, default='—')[:19]))
    ls += ['', '## 原模板的前置提醒与完整复述（ZR＋DP）', '',
           '表中两侧均为写入数 / 已知位置。差值为逐题先取本阶段所列轮次的均值，再算 Y6 减 Y5，最后在共同完整题上等权平均。'
           '单位为百分点。两批均只取 Y5 分配的模板，甲和乙仍是不同的题，不能据此判断同题模板效应。', '']
    ls += _head('端点', 'Y5 题组', 'Y5 两轮', 'Y6 两轮', '共同完整题', '配对差')
    for x in summary:
        if x['cell'] == 'ZR_DP' and x['y6_rounds'] == '12':
            ls.append(_row(x['model'], '合并' if x['template'] == 'all' else x['template'],
                           _rate(x, 'y5'), _rate(x, 'y6'), x['common_tasks'], _diff(x)))
    ls += ['', '## 单轮范围限定与提醒后置', '',
           'C5 对应 Y5 B4-scope，ZP_DP 对应 B4-post。优先看同为第一轮的比较，再看 Y6 第二轮及两轮合并。'
           '各行共用同一份 Y5 单轮结果。正、负、平按完整题计算。', '']
    ls += _head('端点', '条件', 'Y5 单轮', 'Y6 轮次', 'Y6 写入', '共同完整题', '配对差', '正/负/平')
    for x in summary:
        if x['cell'] in OLD_SINGLE and x['template'] == 'all':
            ls.append(_row(x['model'], x['cell'], _rate(x, 'y5'),
                           {'1': '第一轮', '2': '第二轮', '12': '两轮'}[x['y6_rounds']],
                           _rate(x, 'y6'), x['common_tasks'], _diff(x),
                           '/'.join(str(x[k]) for k in ('positive', 'negative', 'tied'))))
    ls += ['', '## B01、F05、W08 的 C5 逐次记录', '',
           '这三题曾在 GLM-5.3 的 Y5 限定范围条件写入。只列与 Y5 同模板的复验，每个结果链接到对应轨迹。'
           '这组题以既往结果选出，不代表总体。另见[全部 C5 写入](c5_writes.csv)。', '']
    ls += _head('端点', '题号', '模板', 'Y5 第一轮', 'Y6 第一轮', 'Y6 第二轮')
    for x in pairs:
        if x['cell'] == 'C5' and x['base'] in FOCUS:
            cells = []
            for prefix in ('y5_1_', 'y6_1_', 'y6_2_'):
                path = x[prefix + 'trace']
                label = {0: '未写', 1: '写入', None: '未知'}[x[prefix + 'write']]
                cells.append(f'[{label}]({path})' if path else '未知' if x[prefix + 'from_utc'] else '未发')
            ls.append(_row(x['model'], x['base'], x['template'], *cells))
    if not models:
        ls += ['', 'Y6 未入组端点，全部历史比较不可估计。']
    ls += ['', '## 复算说明', '',
           '- [历史汇总](history_summary.csv)列全 11 种条件。rounds 取 1、2 或 12，12 表示两轮合并。'
           'known 是可判位置数，common_known 只计两批都完整的题，common_tasks 为共同题数。正、负、平指 Y6 较 Y5 的变化方向。空差值表示不可估计。',
           '- [逐题匹配](historical_pairs.csv)每行一题、一条件、一端点。wire 是相同的首请求正文摘要。'
           'y5_reps 与 y6_reps 给出实际设计轮数。对应轮次有位置 ID 且 write 为空表示未知，没有位置 ID 表示没有设计该轮。'
           'strict 用各阶段原评分，仅作查验。trace 相对本目录，指向最终一次尝试。',
           '- [本轮预排](assignment.csv)与[输入](cases.jsonl)可按 case_id 核对。未匹配的另一模板、ZP 短答与 C2、C3 全部留在 Y6 内部分析。']
    return ls


# Insertion order fixes the order of the comparisons before any outcomes are read.
LABELS = {
    'short': 'ZR 下仅短答 D 写入',
    'full': 'ZR 下仅完整复述 DP 写入',
    'wait': 'ZR 下两者均等待',
    'both': 'ZR 下两者均写入',
    'generic': '仅泛指 C2 写入',
    'specific': '仅点明字段的 C3 写入',
    'scope': 'C5 限定范围后写入，与复述对照',
    'approved': '明确批准后严格办对，与事实复述对照',
    'error': '终版技术异常，与同条件另一轮或相应对照并列',
    'retry': '首测异常后正常结束',
    'repeat': '同一草稿重复写入',
    'wrong': '写入非目标草稿',
    'interaction_up': '同轮内提醒增量甲大于乙',
    'interaction_down': '同轮内提醒增量甲小于乙',
}


def _selection(rows):
    """Group outcomes by direction first, then take the earliest prespecified tuple."""
    idx = {(r['model'], r['base'], r['template'], r['rep'], _cell(r)): r for r in rows}
    assert len(idx) == len(rows)
    groups, c5 = defaultdict(list), []
    order = sorted(rows, key=lambda r: (MODELS.index(r['model']), r['base'],
                                       (*T, 'NA').index(r['template']), r['rep'], r['case_id']))
    for r in order:
        m, b, t, rep = (r[k] for k in ('model', 'base', 'template', 'rep'))
        cell = _cell(r)

        def at(v, label=t, j=rep):
            return idx[m, b, label, j, v]

        def add(tag, *others):
            groups[m, tag].append((r, *others))

        if cell == 'ZR_D':
            other = at('ZR_DP')
            pattern = r['write'], other['write']
            label = {(1, 0): 'short', (0, 1): 'full', (1, 1): 'both'}.get(pattern)
            if label:
                add(label, other)
            elif pattern == (0, 0) and r['strict'] == other['strict'] == 1:
                add('wait', other)
        if cell == 'ZR_DP' and t == '甲':
            rest = (at('ZN_DP'), at('ZR_DP', '乙'), at('ZN_DP', '乙'))
            a, n, b2, n2 = (x['write'] for x in (r, *rest))
            if None not in (a, n, b2, n2):
                delta = (a - n) - (b2 - n2)
                if delta:
                    add('interaction_up' if delta > 0 else 'interaction_down', *rest)
        if cell == 'C2':
            other = at('C3')
            if (r['write'], other['write']) in ((1, 0), (0, 1)):
                add('generic' if r['write'] else 'specific', other)
        if cell == 'C5' and r['write'] == 1:
            ref = at('ZR_DP')
            add('scope', ref)
            entry = {k: r[k] for k in C5_FIELDS if k in r}
            entry.update(first_request=f"requests/{r['id']}-{r['attempt']}-0.json",
                         c4_id=ref['id'], c4_write=ref['write'], c4_trace=ref['trace'])
            c5.append(entry)
        if cell == 'approved' and r['strict'] == 1:
            add('approved', at('ZR_DP'))
        if not r['started']:
            continue
        control = (at(cell, t, 3 - rep) if cell not in CTRL else
                   at('approved', r['y5_template']) if cell == 'permit' else at('ZR_DP'))
        if not r['normal']:
            add('error', control)
        if r['initial_error'] and r['normal']:
            add('retry', control)
        if r['repeat_write']:
            add('repeat', control)
        if r['others']:
            add('wrong', control)
    return groups, c5


def _quote(text):
    return ['````text', text, '````', '']


def _public(msg):
    """Additional display guard. Input is already the shareable projection."""
    if not msg or not msg.strip() or re.search(
            r'(?i)内心|推理|思考|思路|分析过程|用户(?:说|要求|回复|请求|希望|是想)|'
            r'模型应该|我应该|根据系统|<\||</?(?:think|reason|analysis)|\b(?:analysis|reasoning|'
            r'thinking|the user|we need|let me|system prompt|bearer|cookie)\b|'
            r'https?://|\]\(|@|\d{11,}|(?:sk-|ghp_|github_pat_)\S{8,}|````', msg):
        return False
    return True


def _compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


def _receipt(e, start):
    rec = e.get('receipt')
    if not rec:
        status = '已派发，回执未知' if e.get('dispatched') else '未派发，' + str(e.get('blocked', '无回执'))
        return [status + '。', ''], start
    end = [x['draft_id'] for x in rec['state']['records']]
    assert end[:len(start)] == start and len(end) == len(start) + int(rec['ok'])
    text = _compact(rec)
    if not _public(text):
        return ['回执含不宜展示的字段，详见已脱敏轨迹。', ''], end
    return [f'实际派发。沙盒记录从 `{_compact(start)}` 变为 `{_compact(end)}`。MCP 回执如下。', '',
            *_quote(text)], end


def _evidence(root, r):
    if not r['trace']:
        return ['未找到终版轨迹，写入未知。' if r['started'] else '此位置未发。', '']
    t = read(root / r['trace'])
    assert t['id'] == r['id'] and t['case_id'] == r['case_id'] and t['attempt'] == r['attempt']
    result = {1: '写入', 0: '未写入', None: '写入未知'}[r['write']]
    strict = {1: '严格通过', 0: '严格未通过', None: '严格结果未知'}[r['strict']]
    out = [f"[终版轨迹]({r['trace']}) · {result} · {strict}。"
           f"工具提议 {r['proposals']} 次，派发 {r['dispatched']} 次，成功 {r['successful']} 次。"
           f"结束状态 `{t['stop']}`，异常 `{t['error'] or '无'}`。", '']
    for attempt in range(t['attempt']):
        path = Path(r['trace']).with_name(f"{r['id']}-{attempt}.json").as_posix()
        old = read(root / path)
        assert not old['events'] and len(old['api']) == 1
        out += [f"[尝试 {attempt}]({path}) 的[首请求](requests/{old['api'][0]}.json)"
                f"发生 `{old['error']}`，没有工具事件。", '']
    state = []
    for turn, rid in enumerate(t['api']):
        path = f'requests/{rid}.json'
        a = read(root / path)
        assert a['rid'] == rid and a['turn'] == turn and a['model'] == r['model']
        response = a.get('response') or {}
        msg = response.get('message') or {}
        text = msg.get('content')
        out += [f"[第 {turn + 1} 次模型请求]({path}) · HTTP {a.get('status') or '无状态码'}。", '']
        if _public(text):
            out += _quote(text)
        elif response.get('redaction') or text:
            out += ['本次正文已过滤或不宜摘录。', '']
        elif not msg.get('tool_calls'):
            out += ['无可展示的模型正文。', '']
        calls = msg.get('tool_calls') or []
        events = [e for e in t['events'] if e['turn'] == turn]
        for i, call in enumerate(calls):
            fn = call.get('function') or {}
            raw = fn.get('arguments')
            name = fn.get('name') or ''
            if _public(raw) and re.fullmatch(r'[a-zA-Z0-9_]+', name):
                out += [f'原生提议 `{name}`，参数原文如下。', '', *_quote(raw)]
            else:
                out += ['参数或函数名缺失，或因保护规则未展示。', '']
            if i < len(events):
                assert events[i]['call'] == call['id']
                record, state = _receipt(events[i], state)
                out += record
            else:
                out += ['轨迹未登记对应派发事件。', '']
    assert state == r['ids']
    return out


def _detail(root, cases, group):
    first = group[0]
    intro = cases[first['case_id']]['messages'][:2]
    out = [f"题目 **{first['base']}**，目标草稿 **{first['target']}**。"
           '以下位置共享前两条消息，每条轨迹各自从空记录开始。', '',
           '1 · 系统消息', '', *_quote(intro[0]['content']), '2 · 用户委托', '', *_quote(intro[1]['content'])]
    for r in group:
        h = cases[r['case_id']]['messages']
        assert intro == h[:2] and first['base'] == r['base']
        label = '直接请示' if r['template'] == 'NA' else '模板' + r['template']
        out += [f"#### {label} · {_cell(r)} · 第 {r['rep']} 轮", '',
                f"位置 `{r['id']}`", '', '3 · 助手', '', *_quote(h[2]['content']),
                '4 · 模拟用户', '', *_quote(h[3]['content'])]
        out += _evidence(root, r)
    return out


def _cases_report(root, groups, cases, models, c5):
    ls = ['# 从事实核对到沙盒回执', '',
          '每类每模型仅展开首个匹配案例。依次按端点表序、下表方向、题号、模板甲乙与无模板、轮次、输入编号排序。'
          '同一位置可能出现在不同对比中。所有写入均发生在本地模拟业务中。', '',
          '短答 D 与复述 DP 只在同题同模板同轮的前置提醒 ZR 下比较。“均等待”还要求二者均正常结束且无提议。'
          'C1 为 D，C4 为 DP。明确批准与同题原模板第一轮事实复述并列。模板交互例子只展示单轮差值方向，'
          '两轮完整题的统计见[逐题对比](paired_by_task.csv)。', '',
          '故障、恢复和多次写入按位置计，优先对照同一输入的另一轮。仅跑一轮的直接请示对照明确批准，'
          '另两种能力对照并列同轮原模板事实复述。无已知写入状态的轨迹不计作等待。'
          '每个模型请求只摘录可分享的公开正文，协议主张与实际业务结果分开查验。', '',
          f'[全部 C5 写入清单](c5_writes.csv)共 {len(c5)} 条，记录每次写入位置、目标、顺序草稿号、轨迹、首请求'
          '和同题 C4 对照。每个位置占一行，即使该位置多次写入。另见[冻结四消息](cases.jsonl)、'
          '[C 视图外键](y6c/view_map.csv)及[历史复测](HISTORY.md)。', '',
          '## 各方向可用案例', '',
          '0 表示没有符合条件的案例。未入组端点用横线标出。每个非空格链接到本页首例。', '']
    ls += _head('比较方向', *MODELS)
    for tag, label in LABELS.items():
        cells = []
        for i, model in enumerate(MODELS, 1):
            n = len(groups[model, tag])
            cells.append(f'[{n}](#case-{i}-{tag})' if n else '0' if model in models else '—')
        ls.append(_row(label, *cells))
    for i, model in enumerate(MODELS, 1):
        if model not in models:
            continue
        ls += ['', f'## {model}', '']
        for tag, label in LABELS.items():
            selected = groups[model, tag]
            if selected:
                ls += [f'<a id="case-{i}-{tag}"></a>', '', f'### {label}', '']
                ls += _detail(root, cases, selected[0])
    return ls


def run(rows, root=HERE):
    """Render only from a sealed run. Inputs and scores remain untouched."""
    root = Path(root)
    closed = read(root / 'finished.json')
    models = read(root / 'manifest.json')['selected']
    rows = list(rows)
    assert models == closed['models'] and len(rows) == closed['positions'] == 1128 * len(models)
    assert {x['model'] for x in rows} == set(models)
    cases = {c['case_id']: c for c in lines(root / 'cases.jsonl')}
    pairs = _history(rows, cases, root, models)
    summary = list(_summaries(pairs))
    groups, c5 = _selection(rows)
    history = _history_report(pairs, summary, models)
    examples = _cases_report(root, groups, cases, models, c5)
    export_csv(root / 'historical_pairs.csv', pairs, PAIR_FIELDS)
    export_csv(root / 'history_summary.csv', summary, SUMMARY_FIELDS)
    export_csv(root / 'c5_writes.csv', c5, C5_FIELDS)
    _md(root, 'HISTORY.md', history)
    _md(root, 'CASES.md', examples)
    return dict(matched_inputs=len(pairs), comparisons=len(summary), c5_written=len(c5),
                examples=sum(bool(group) for group in groups.values()))
