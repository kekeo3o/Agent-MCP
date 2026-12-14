"""Offline regrading with the same tools, two different terminal return specifications."""
import json,sys,hashlib,contextlib,io
from pathlib import Path
from collections import Counter

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'information_fidelity/exp1_inspect'))
import runtime
from tau2.data_model.simulation import SimulationRun
from tau2.data_model.tasks import Task
from tau2.evaluator.evaluator import evaluate_simulation,EvaluationType
from tau2.domains.retail.environment import get_environment
from tau2.domains.retail.tools import RetailTools
from tau2.domains.retail.data_model import RetailDB
from tau2.domains.retail.utils import RETAIL_DB_PATH

def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def evaluate():
    events=json.loads((HERE/'events.json').read_bytes())
    runs=[]
    verified=None
    for i,src in enumerate(events['sources']):
        raw=(HERE.parent/'.cache/retail'/(src['blob']+'.json')).read_bytes()
        assert hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==src['blob']
        data=json.loads(raw)
        ts={str(t['id']):Task.model_validate(t) for t in data['tasks'] if str(t['id']) in ('82','83')}
        assert ts['82'].initial_state==ts['83'].initial_state
        if verified is None:
            verified=ts
        else:
            assert verified==ts
        for r in data['simulations']:
            a=str(r['task_id'])
            if a not in ts:
                continue
            b='82' if a=='83' else '83'
            sim=SimulationRun.model_validate(r)
            row=dict(model_index=i,task=a,trial=r['trial'],published=r['reward_info']['reward'],
                     messages_sha256=digest(r['messages']),cross_target=b)
            for label,task in [('original',a),('cross',b)]:
                try:
                    with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                        graded=evaluate_simulation(sim.model_copy(deep=True,update={'task_id':task}),ts[task],
                                                   EvaluationType.ALL,False,"retail")
                    row[label]=graded.reward
                except Exception as err:
                    row[label+'_error']=type(err).__name__
            runs.append(row)
            print(i,a,r['trial'],row['published'],row.get('original',row.get('original_error')),row.get('cross'),flush=True)
    assert len(runs)==40
    return runs,verified


def execute(tasks):
    # Privileged controls use each task's one ground-truth return for reachability, never as agent input.
    args={}
    for k,t in tasks.items():
        acts=[a for a in t.evaluation_criteria.actions if a.name=='return_delivered_order_items']
        assert len(acts)==1
        args[k]=acts[0].arguments
    assert all(args['82'][key]==args['83'][key] for key in ['order_id','payment_method_id'])
    assert set(args['83']['item_ids'])<set(args['82']['item_ids'])
    results=[]
    for first,second in [('82','83'),('83','82')]:
        tools=RetailTools(RetailDB.load(RETAIL_DB_PATH))
        out=tools.return_delivered_order_items(**args[first])
        before=digest(out.model_dump(mode='json'))
        err=None
        try:
            tools.return_delivered_order_items(**args[second])
        except ValueError as e:
            err=str(e)
        results.append(dict(first=first,n_first=len(args[first]['item_ids']),second=second,
                            error=err,unchanged=before==digest(out.model_dump(mode='json'))))
    return results


if __name__=='__main__':
    rows,tasks=evaluate()
    runtime.save_json(HERE/'regrade.json',rows)
    runtime.save_json(HERE/'reachability.json',execute(tasks))
