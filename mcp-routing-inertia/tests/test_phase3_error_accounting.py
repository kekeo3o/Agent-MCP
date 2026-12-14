from routing_inertia.phase3.agent_analysis import partition_trial_errors

def test_only_finished_directory_claims_are_coordination():
    records=[dict(task_id='a',condition='x'),dict(task_id='c',condition='x')]
    claim=lambda task:dict(task_id=task,condition='x',infrastructure_error="RuntimeError('Interrupted trial has no completion; preserve partial filesystem')")
    error=dict(task_id='c',condition='x',infrastructure_error="TimeoutError('model transport')")
    errors=[claim('a'),claim('b'),error]
    infrastructure,coordination=partition_trial_errors(errors,records,True)
    assert coordination==[errors[0]]
    assert infrastructure==[errors[1],error]

def test_serial_errors_never_become_coordination_skips():
    error=dict(task_id='a',condition='x',infrastructure_error="FileExistsError('trial folder')")
    infrastructure,coordination=partition_trial_errors([error],[dict(task_id='a',condition='x')],False)
    assert infrastructure==[error] and not coordination
