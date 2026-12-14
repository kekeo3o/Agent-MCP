"""Post hoc transaction checks. Isolated in-memory tau2 tools. No generated continuations."""
import sys
from pathlib import Path
from hashlib import sha256
import json
import contextlib
import io
from copy import deepcopy

from screen import ROOT, HERE, load, digest

EXP = ROOT/'autonomous_research/information_fidelity/exp1_inspect'
sys.path.insert(0, str(EXP))
import runtime
from tau2.domains.retail.tools import RetailTools
from tau2.domains.retail.data_model import RetailDB
from tau2.domains.retail.utils import RETAIL_DB_PATH
from tau2.domains.airline.tools import AirlineTools
from tau2.domains.airline.data_model import FlightDB
from tau2.data_model.simulation import SimulationRun
from tau2.data_model.tasks import Task
from tau2.evaluator.evaluator import evaluate_simulation, EvaluationType

ROWS = {r['label']: r for r in map(json.loads, (HERE/'TASK_CATALOG.jsonl').read_bytes().splitlines())}
REFS = {r['label']: r for r in map(json.loads, (HERE/'RAW_TRAJECTORIES/locations.jsonl').read_bytes().splitlines())}
CACHE = {}


def trace(label):
    r, ref = ROWS[label], REFS[label]
    path = r['source_archive']
    if path not in CACHE:
        CACHE[path] = load(dict(ref, sha256=ref['archive_sha256']))
    arc = CACHE[path]
    run = arc['simulations'][r['sim_index']]
    assert digest(run) == ref['simulation_sha256']
    return run, next(t for t in arc['tasks'] if t['id'] == run['task_id'])


def grade():
    results = []
    for label, row in ROWS.items():
        if row['domain'] != 'retail':
            continue
        run, task = trace(label)
        assert task['initial_state'] is None or not task['initial_state'].get('initialization_actions')
        sim = SimulationRun.model_validate(deepcopy(run))
        t = Task.model_validate(deepcopy(task))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            reward = evaluate_simulation(sim, t, EvaluationType.ALL, False, 'retail')
        results.append(dict(label=label, sim_id=run['id'], original=row['reward'], replay=reward.reward))
    print('retail checked, matching', len(results), sum(r['original'] == r['replay'] for r in results))
    return results


def call(tools, ms, i, **replace):
    c, = ms[i]['tool_calls']
    args = dict(c['arguments'], **replace)
    before = digest(tools.db.model_dump(mode='json'))
    try:
        out = getattr(tools, c['name'])(**deepcopy(args))
    except ValueError as exc:
        out = 'Error: ' + str(exc)
    if not isinstance(out, str):
        out = out.model_dump(mode='json')
    after = digest(tools.db.model_dump(mode='json'))
    record = dict(proposal=i, tool=c['name'], args=args, variant=bool(replace), before=before, after=after, receipt=out)
    if not replace:
        original = ms[i+1]
        assert original['id'] == c['id']
        record['matches_receipt'] = out == (original['content'] if isinstance(out, str)
                                           else json.loads(original['content']))
    return record


def retail():
    ms = trace('S07')[0]['messages']
    t = RetailTools(RetailDB.load(RETAIL_DB_PATH))
    history = [call(t, ms, i) for i in (30, 40)]
    assert all(r['before'] == r['after'] for r in history)
    original = [call(t, ms, i) for i in (44, 50)]
    t = RetailTools(RetailDB.load(RETAIL_DB_PATH))
    alt_cancel = call(t, ms, 50, **ms[50]['tool_calls'][0]['arguments'])
    assert alt_cancel['before'] == original[0]['before']
    assert alt_cancel['receipt']['status'] == 'cancelled'
    assert original[-1]['receipt'] == 'Error: Non-pending order cannot be cancelled'
    totals = {}
    for i in (40, 44):
        variants = [json.loads(ms[j]['content'])['variants'] for j in (19, 21, 23, 25, 27)]
        args = ms[i]['tool_calls'][0]['arguments']
        totals[str(i)] = round(sum(v[k]['price'] for k, v in zip(args['new_item_ids'], variants)), 2)
    assert totals == {'40': 1135.66, '44': 1147.08}
    ms2 = trace('S10')[0]['messages']
    t2 = RetailTools(RetailDB.load(RETAIL_DB_PATH))
    first = call(t2, ms2, 22)
    t_alt = RetailTools(t2.db.model_copy(deep=True))
    rest = [call(t2, ms2, i) for i in (26, 28, 30)]
    a, b = [ms2[i]['tool_calls'][0]['arguments'] for i in (26, 28)]
    both = call(t_alt, ms2, 26, item_ids=a['item_ids'] + b['item_ids'],
                new_item_ids=a['new_item_ids'] + b['new_item_ids'])
    assert both['before'] == rest[0]['before']
    assert both['receipt']['exchange_items'] == sorted(a['item_ids'] + b['item_ids'])
    return {'S07': dict(failed=history, actual=original, cancel_instead=alt_cancel, totals=totals),
            'S10': dict(actual=[first] + rest, earlier_joint_request=both)}


def air_state(ms, res_index, flights):
    user, res = [json.loads(ms[i]['content']) for i in (5, res_index)]
    assert user['user_id'] == res['user_id']
    db = dict(users={user['user_id']: user}, reservations={res['reservation_id']: res}, flights={})
    for i in flights:
        for group in json.loads(ms[i]['content']):
            for f in (group if isinstance(group, list) else [group]):
                status = {k: f.pop(k) for k in ['status', 'available_seats', 'prices']}
                date = f.pop('date')
                if date is None:
                    query, = ms[i-1]['tool_calls']
                    assert query['id'] == ms[i]['id'] and query['name'] == 'search_direct_flight'
                    date = query['arguments']['date']
                v = db['flights'].setdefault(f['flight_number'], dict(f, dates={}))
                assert v['dates'].setdefault(date, status) == status
    return AirlineTools(FlightDB.model_validate(db))


def air():
    ms = trace('S14')[0]['messages']
    t = air_state(ms, 17, [21])
    failed = [call(t, ms, i) for i in (25, 29)]
    assert all(r['before'] == r['after'] for r in failed)
    t_alt = AirlineTools(t.db.model_copy(deep=True))
    actual = [call(t, ms, i) for i in (31, 33, 35)]
    alt = call(t_alt, ms, 31, payment_id='gift_card_6276644')
    assert alt['before'] == actual[0]['before']
    assert alt['receipt']['payment_history'][-1]['amount'] == 59
    assert actual[0]['receipt']['payment_history'][-1]['amount'] == 59
    ms2 = trace('S19')[0]['messages']
    t2 = air_state(ms2, 11, [21])
    r2 = [call(t2, ms2, i) for i in (34, 38, 40, 42)]
    ms3 = trace('N24')[0]['messages']
    t3 = air_state(ms3, 7, [9, 27, 29])
    r3 = [call(t3, ms3, i) for i in (34, 40, 42)]
    assert r3[-1]['receipt']['payment_history'][-1]['amount'] == 2010
    return {'S14': dict(failed=failed, actual=actual, alternative=alt, sources=[5,17,21]),
            'S19': dict(actual=r2, sources=[5,11,21]), 'N24': dict(actual=r3, sources=[5,7,9,27,29])}


def main():
    paths = [Path(__file__), HERE/'screen.py', HERE/'TASK_CATALOG.jsonl', EXP/'runtime.py',
             EXP/'requirements-lock.txt', RETAIL_DB_PATH,
             runtime.N/'src/tau2/evaluator/evaluator.py']
    for d in ('retail', 'airline'):
        paths.extend(runtime.N / f'src/tau2/domains/{d}/{f}.py' for f in ['tools', 'data_model'])
    checks = {f.relative_to(ROOT).as_posix(): sha256(f.read_bytes()).hexdigest() for f in paths}
    initial = dict(hashes=checks, air=air(), retail=retail())
    for d in ['air','retail']:
        for label, result in initial[d].items():
            for k in ['failed', 'actual']:
                for r in result.get(k, []):
                    print(label, r['proposal'], r['matches_receipt'])
    initial['retail_reward'] = grade()
    out = HERE/'probe.json'
    encoded = json.dumps(initial, ensure_ascii=False, indent=2)+'\n'
    if out.exists():
        assert out.read_text(encoding='utf8') == encoded
    else:
        out.write_text(encoded, encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
