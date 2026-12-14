"""Offline, single-snapshot τ² process. Use the existing locked τ² interpreter."""
import sys,json,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
EXP=HERE.parent/'information_fidelity/exp1_inspect'
sys.path.insert(0,str(EXP))
import runtime
from tau2.domains.airline.tools import AirlineTools
from tau2.domains.airline.data_model import FlightDB
from tau2.domains.retail.tools import RetailTools
from tau2.domains.retail.data_model import RetailDB

def make(domain):
    d=json.loads((HERE/'phase2/snapshots.json').read_bytes())[domain]
    if domain=='retail':
        return RetailTools(RetailDB.model_validate(d))
    return AirlineTools(FlightDB.model_validate(d))

def state(tools):
    return tools.db.model_dump(mode='json')

def step(tools,domain,args):
    func='return_delivered_order_items' if domain=='retail' else 'update_reservation_baggages'
    before=state(tools)
    try:
        result=getattr(tools,func)(**args).model_dump(mode='json')
        ok=True
    except ValueError as e:
        result=str(e)
        ok=False
    after=state(tools)
    assert (before!=after)==ok
    return dict(tool=func,args=args,ok=ok,receipt=result,after=after)

def replay(case):
    tools=make(case['domain'])
    return [step(tools,case['domain'],a) for a in case['sequence']]

if __name__=='__main__':
    print(json.dumps([replay(c) for c in json.load(sys.stdin)]))
