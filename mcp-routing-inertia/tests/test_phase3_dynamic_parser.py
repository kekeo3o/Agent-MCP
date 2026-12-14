from routing_inertia.phase3.dynamic_external import batch_trace,fast_components,resource_size
from routing_inertia.phase2.history import Tokens,components
def test_parallel_calls_do_not_expose_in_batch_results():
    tool=dict(name='read',description='Read fixture',input_schema={'type':'object'})
    def step(index,start,end):
        return dict(step_id=index,server_id='s',tool_name='read',arguments={},result={'isError':False},status='success',started_at=f'2026-01-01T00:00:0{start}+00:00',ended_at=f'2026-01-01T00:00:0{end}+00:00')
    _,_,batches=batch_trace(dict(tool_specs={'s':[tool]},steps=[step(0,0,3),step(1,1,2),step(2,3,4)]))
    assert [len(b['calls']) for b in batches]==[2,1]
def test_fast_components_preserve_actual_inputs():
    history=[{'calls':[dict(name='s::read',arguments={'path':'fixture'},observation={'text':'hello world'})]},
             {'calls':[dict(name='s::read',arguments={'path':'fixture2'},observation={'text':'中英文 test\\n'})]}]
    tokens=Tokens();budgets=dict(I=48,A=64,O=160)
    old,_=components(history,budgets,tokens);new,_=fast_components(history,budgets,tokens,{},{} )
    assert old==new
def test_resource_measurement_uses_only_supplied_prefix():
    history=[{'calls':[dict(arguments={},observation={'text':'small'})]}]
    before=resource_size(history,{})
    future={'calls':[dict(arguments={},observation={'text':'x'*10000})]}
    assert resource_size(history,{})==before and resource_size(history+[future],{})[0]>before[0]
