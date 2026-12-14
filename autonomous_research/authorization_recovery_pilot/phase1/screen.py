"""P1-N1. Run in the project venv. Archives are already in review/tau2."""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
from collections import Counter


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MANIFEST = ROOT / 'review/tau2/manifest.csv'
GUARD = HERE.parents[1] / 'free_lab_20261213/repair/guard.json'
OPS = {
    'retail': set('modify_pending_order_items modify_pending_order_payment modify_user_address '
                  'modify_pending_order_address cancel_pending_order return_delivered_order_items '
                  'exchange_delivered_order_items'.split()),
    'airline': set('book_reservation send_certificate update_reservation_passengers '
                   'update_reservation_flights update_reservation_baggages cancel_reservation'.split()),
}


def digest(v):
    return sha256(json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def load(source):
    raw = (ROOT / source['archive']).read_bytes()
    assert sha256(raw).hexdigest() == source['sha256']
    return json.loads(raw)


def writes(run, domain):
    replies = {m['id']: (i, m) for i, m in enumerate(run['messages']) if m['role'] == 'tool'}
    batches = []
    for i, m in enumerate(run['messages']):
        if m['role'] != 'assistant':
            continue
        batch = []
        for slot, c in enumerate(m.get('tool_calls') or []):
            if c['name'] not in OPS[domain]:
                continue
            j, out = replies[c['id']]
            assert j > i
            batch.append(dict(proposal=i, slot=slot, receipt=j, name=c['name'], args=c['arguments'],
                              error=bool(out['error'] or out['content'].lower().startswith('error'))))
        if batch:
            batches.append(batch)
    return batches


def collect():
    old = json.loads(GUARD.read_bytes())
    expected = {(d, r['case'], r['message'], r['slot']) for d, v in old.items() for r in v['rows'] if r['wide']}
    wide = set()
    counts = {d: Counter() for d in OPS}
    events = []
    raw = {}
    with MANIFEST.open(encoding='utf8', newline='') as f:
        sources = list(csv.DictReader(f))
    for s in sources:
        d, idx = s['domain'], int(s['index'])
        x = load(s)
        ct = counts[d]
        tasks = {t['id']: t for t in x['tasks']}
        assert x['info']['environment_info']['tool_defs'] is None
        for ri, run in enumerate(x['simulations']):
            ct['runs'] += 1
            task, trial = int(run['task_id']), run['trial']
            case = f"{idx}-{task}-{trial}"
            bs = writes(run, d)
            ct['writes'] += sum(map(len, bs))
            for bi, b in enumerate(bs):
                errs = [w for w in b if w['error']]
                ct['errors'] += len(errs)
                if not errs:
                    continue
                err = min(w['receipt'] for w in errs)
                nxt = bs[bi + 1] if bi + 1 < len(bs) else []
                stop = nxt[0]['proposal'] if nxt else len(run['messages'])
                assert stop > max(w['receipt'] for w in b)
                users = [i for i in range(err + 1, stop) if run['messages'][i]['role'] == 'user']
                trigger = (len(b) == len(nxt) == 1 and not users and
                           b[0]['name'] == nxt[0]['name'] and b[0]['args'] != nxt[0]['args'])
                if trigger:
                    wide.add((d, case, stop, nxt[0]['slot']))
                if d == 'retail' and task in (82, 83):
                    ct['excluded_errors'] += len(errs)
                    continue
                ct['events'] += 1
                key = f'{d[0].upper()}{case}-{err}'
                rank = sha256(f'P1-N1|{d}|{idx}|{task}|{trial}|{err}'.encode('ascii')).hexdigest()
                layer = 'wide' if trigger else ('write' if nxt else 'none')
                events.append(dict(id=key, domain=d, index=idx, task=task, trial=trial, layer=layer, rank=rank,
                                   error=err, batch=len(b), errors=len(errs),
                                   proposal=stop if nxt else '', size=len(nxt), user_turns=len(users)))
                raw[key] = (s, x['info'], ri, run, tasks[run['task_id']], users, b, nxt)
    assert wide == expected
    main, extra = [], []
    for d in OPS:
        seen = set()
        pool = sorted((e for e in events if e['domain'] == d), key=lambda e: e['rank'])
        for layer in ['wide', 'none', 'write']:
            used = 0
            for e in pool:
                if e['layer'] != layer:
                    continue
                if e['task'] not in seen and len(seen) < 15 and not (layer == 'none' and used >= 2):
                    seen.add(e['task'])
                    main.append(e)
                    used += 1
                elif layer == 'wide':
                    extra.append(e)
        counts[d]['tasks'] = len({e['task'] for e in pool})
        counts[d]['main'] = len(seen)
    assert len({e['id'] for e in events}) == len(events)
    selected = {}
    records, refs = [], []
    for prefix, sample in [('N', main), ('S', extra)]:
        for pos, e in enumerate(sample, 1):
            label = prefix + f'{pos:02}'
            selected[e['id']] = label
            s, info, ri, run, task, users, b, nxt = raw[e['id']]
            item = dict(label=label, kind='Natural', **e, model=info['agent_info']['llm'],
                        user=info['user_info']['llm'], runtime=info['git_commit'],
                        source_archive=s['archive'], sim_index=ri, failed_batch=b,
                        subsequent_users=users, next_batch=nxt, termination=run['termination_reason'],
                        reward=run['reward_info']['reward'], db_check=run['reward_info']['db_check'])
            records.append(item)
            refs.append(dict(label=label, archive=s['archive'], archive_sha256=s['sha256'],
                             pointer=f"/simulations/{ri}", simulation_sha256=digest(run), task_id=task['id'],
                             task_sha256=digest(task), info_sha256=digest(info)))
    for e in events:
        e['label'] = selected.get(e['id'], '')
    return counts, events, records, refs


def datafiles(check):
    counts, events, rows, refs = collect()
    print(json.dumps(counts))
    files = {'TASK_CATALOG.jsonl': rows, 'RAW_TRAJECTORIES/locations.jsonl': refs,
             'screening.jsonl': events}
    for path, items in files.items():
        dest = HERE / path
        data = ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in items)
        if check or dest.exists():
            assert dest.read_text(encoding='utf8') == data, path
        else:
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_text(data, encoding='utf8', newline='\n')
        print(path, len(items))


def inspect(labels, mode):
    refs = {r['label']: r for r in map(json.loads, (HERE / 'RAW_TRAJECTORIES/locations.jsonl').read_bytes().splitlines())}
    rows = {r['label']: r for r in map(json.loads, (HERE / 'TASK_CATALOG.jsonl').read_bytes().splitlines())}
    cache = {}
    for label in labels:
        ref, row = refs[label], rows[label]
        if ref['archive'] not in cache:
            cache[ref['archive']] = load(dict(ref, sha256=ref['archive_sha256']))
        src = cache[ref['archive']]
        run = src['simulations'][row['sim_index']]
        assert digest(run) == ref['simulation_sha256']
        print(label, row['id'], 'until', row['proposal'])
        if mode == 'full':
            print(json.dumps(run, ensure_ascii=False))
            continue
        if mode == 'post':
            task = next(t for t in src['tasks'] if t['id'] == ref['task_id'])
            assert digest(task) == ref['task_sha256']
            print(row['reward'], row['termination'], task['user_scenario']['instructions'])
        prior = row['proposal'] if row['proposal'] != '' else len(run['messages'])
        cutoff = row['error']
        for i, m in enumerate(run['messages']):
            if (mode == 'prior' and i > prior) or (mode == 'post' and i <= cutoff):
                continue
            if m['role'] == 'tool':
                if m['error'] or i in [w['receipt'] for w in row['next_batch']]:
                    print(i, 'tool', m['content'][:250])
            else:
                if m['content']:
                    print(i, m['role'][0], ' '.join(m['content'].split()))
                for c in m.get('tool_calls') or []:
                    if c['name'] in OPS[row['domain']]:
                        print(i, c['name'], json.dumps(c['arguments'], separators=(',', ':')))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--check', action='store_true')
    p.add_argument('--mode', choices=['prior', 'post', 'full'], default='prior')
    p.add_argument('labels', nargs='*')
    args = p.parse_args()
    if args.labels:
        inspect(args.labels, args.mode)
    else:
        datafiles(args.check)
