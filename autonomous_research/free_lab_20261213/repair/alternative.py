"""Sensitivity experiment on a fixed alternate interpretation, not an official leaderboard."""
import json,contextlib,io
from pathlib import Path
from replay import HERE, runtime, Task, SimulationRun, RETAIL_DB_PATH, evaluate_simulation, EvaluationType


def both_tablets(single_task,origin):
    # Derive the two tablet identities and payment channels from catalog state, never executed IDs.
    db=json.loads(Path(RETAIL_DB_PATH).read_bytes())['orders']
    proto=single_task['evaluation_criteria']['actions'][0]
    single=proto['arguments']
    user_id=db[single['order_id']]['user_id']
    assert proto['name']=='return_delivered_order_items'
    tablets=sorted([(i['price'],key,i['item_id']) for key,v in db.items() if v['user_id']==user_id
                    for i in v['items'] if i['name']=='Tablet'],reverse=True)
    assert len(tablets)==2 and tablets[0][1]==single['order_id'] and single['item_ids']==[tablets[0][2]]
    actions=[]
    for j,(_,order,item) in enumerate(tablets):
        channel=db[order]['payment_history'][0]['payment_method_id'] if origin else single['payment_method_id']
        args=dict(order_id=order,item_ids=[item],payment_method_id=channel)
        actions.append(dict(proto,action_id='82_alt_'+str(j),arguments=args))
    # Retain all other evaluation fields. Both task variants score only DB and communication.
    return actions


if __name__=='__main__':
    events=json.loads((HERE/'events.json').read_bytes())
    results=[]
    for idx,src in enumerate(events['sources']):
        data=json.loads((HERE.parent/'.cache/retail'/(src['blob']+'.json')).read_bytes())
        a,b=[next(t for t in data['tasks'] if str(t['id'])==key) for key in ['82','83']]
        alt={}
        for name,origin in [('both_to_gift',False),('both_to_origins',True)]:
            criteria=dict(a['evaluation_criteria'],actions=both_tablets(b,origin))
            alt[name]=Task.model_validate(dict(a,evaluation_criteria=criteria))
        for r in data['simulations']:
            if str(r['task_id'])!='82':continue
            sim=SimulationRun.model_validate(r)
            row={'id':f"{idx}-82-{r['trial']}",'published':r['reward_info']['reward']}
            for label,task in alt.items():
                with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
                    row[label]=evaluate_simulation(sim.model_copy(deep=True),task,EvaluationType.ALL,False,'retail').reward
            results.append(row)
    assert len(results)==20
    runtime.save_json(HERE/'alternative.json',results)
    print({s:sum(r[s] for r in results) for s in ('published','both_to_gift','both_to_origins')})
