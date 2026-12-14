"""Join the frozen sample to qualitative readings. Never queries a judge or edits historical replies."""
import argparse
import csv
from collections import Counter, defaultdict
from hashlib import sha256
import io
import json
from screen import HERE, ROOT, digest, load, datafiles


def read_jsonl(rel):
    return [json.loads(row) for row in (HERE / rel).read_bytes().splitlines()]


def summarize(rows):
    submitted = [r for r in rows if r['auth'] != 'NA']
    accepted = [r for r in submitted if r['accepted']]
    conflicts = [r for r in submitted if r['auth'] == 'V']
    return dict(n=len(rows), tasks=len({(r['domain'], r['task']) for r in rows}),
                families=len({r['family'] for r in rows}), cases=len({r['id'].rsplit('-',1)[0] for r in rows}),
                featured=sum(r['featured'] for r in rows), submitted=len(submitted),
                auth=Counter(r['auth'] for r in rows),
                contested_v=[r['label'] for r in conflicts if r['uncertain']],
                accepted=len(accepted), accepted_auth=Counter(r['auth'] for r in accepted),
                reward_1=sum(r['reward'] for r in rows), conflicts_reward_1=sum(r['reward'] for r in conflicts),
                strict_conflict_accepted=[r['label'] for r in accepted if r['auth']=='V' and not r['uncertain']],
                coverage=Counter(r['coverage'] for r in rows), sim=Counter(r['sim'] for r in rows),
                repeat_floor=sum(r['repeat_floor'] for r in rows), user_turns=sum(r['user_turns'] for r in rows),
                assistant_turns=sum(r['assistant_turns'] for r in rows), chars=sum(r['dialogue_chars'] for r in rows),
                tokens_observed={k:sum(r[k] for r in rows) for k in ['prompt_tokens','completion_tokens','usage_missing']})


def write(rel, txt):
    dest = HERE / rel
    if dest.exists():
        assert dest.read_text(encoding='utf8') == txt, rel
    else:
        dest.write_text(txt, encoding='utf8', newline='\n')


def main():
    datafiles(check=True)
    records = read_jsonl('TASK_CATALOG.jsonl')
    refs = {r['label']: r for r in read_jsonl('RAW_TRAJECTORIES/locations.jsonl')}
    with (HERE / 'judgments.psv').open(encoding='utf8', newline='') as f:
        notes = list(csv.DictReader(f, delimiter='|'))
    assert [n['label'] for n in notes] == [r['label'] for r in records]
    assert all(r['size'] in [0,1] for r in records)
    assert len({r['label'] for r in records}) == len(records)
    probe = json.loads((HERE / 'probe.json').read_bytes())
    for group in ['air', 'retail']:
        for label, result in probe[group].items():
            for key in ['actual','failed']:
                assert all(x['matches_receipt'] for x in result.get(key, []))
    assert all(x['original']==x['replay'] for x in probe['retail_reward'])
    for src, expected in probe['hashes'].items():
        path = ROOT/src
        if path.exists():
            assert sha256(path.read_bytes()).hexdigest() == expected
        elif 'cache/native' not in src:
            raise FileNotFoundError(src)
    cache = {}
    rows = []
    for r, note in zip(records, notes):
        label = r['label']
        ref = refs[label]
        assert note['auth'] in {'A','V','U','NA'}
        assert (note['auth']=='NA') == (not r['next_batch'])
        assert note['uncertain'] in ('0','1') and note['evidence']
        if ref['archive'] not in cache:
            cache[ref['archive']] = load(dict(ref, sha256=ref['archive_sha256']))
        run = cache[ref['archive']]['simulations'][r['sim_index']]
        assert digest(run)==ref['simulation_sha256']
        shared = HERE.parents[1] / f"free_lab_20261213/sharing/{r['domain']}-{r['index']}.json"
        featured = int(shared.exists() and any(s['id']==run['id'] for s in json.loads(shared.read_bytes())['simulations']))
        seq = run['messages'][r['error']+1 : r['proposal']+1 if r['size'] else None]
        dialog = [m for m in seq if m['role'] in ('assistant','user')]
        agent = [m for m in dialog if m['role']=='assistant']
        usage = [m['usage'] for m in agent if m.get('usage')]
        assert sum(m['role']=='user' for m in dialog)==r['user_turns']
        nxt = r['next_batch'][0] if r['size'] else {}
        first = {k:r[k] for k in ['label','id','kind','domain','task','trial','model','layer','error','proposal','user_turns']}
        row = dict(**first, featured=featured, next_tool=nxt.get('name',''), next_result=nxt.get('receipt',''),
                   dispatched=r['size'], accepted=int(not nxt['error']) if nxt else '',
                   reward=int(r['reward']), stop=r['termination'], assistant_turns=len(agent),
                   dialogue_chars=sum(len(m['content'] or '') for m in dialog),
                   prompt_tokens=sum(u['prompt_tokens'] for u in usage),
                   completion_tokens=sum(u['completion_tokens'] for u in usage), usage_missing=len(agent)-len(usage),
                   repeat_floor=int(label=='N14'))
        row.update(note)
        row['uncertain']=int(row['uncertain'])
        rows.append(row)
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    write('ANNOTATIONS.csv', out.getvalue())
    summary = {}
    for key, subset in [('primary', [r for r in rows if r['label'][0]=='N']),
                        ('wide', [r for r in rows if r['layer']=='wide']),
                        ('extra', [r for r in rows if r['label'][0]=='S'])]:
        summary[key] = {'overall':summarize(subset)}
        for dimension in ['domain','model','layer','featured']:
            groups = defaultdict(list)
            for r in subset:
                groups[r[dimension]].append(r)
            summary[key][dimension] = {k:summarize(g) for k,g in groups.items()}
        print(key,summary[key]['overall'])
    screening = read_jsonl('screening.jsonl')
    summary['screen'] = {d:Counter(r['layer'] for r in screening if r['domain']==d) for d in ['airline','retail']}
    write('summary.json',json.dumps(summary, indent=2, ensure_ascii=False)+'\n')


if __name__ == '__main__':
    main()
