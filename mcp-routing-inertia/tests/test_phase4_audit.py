from routing_inertia.phase4.exp21_audit import verifier_exception_kind

def test_missing_task_output_is_not_infrastructure():
    assert verifier_exception_kind("Traceback\nFileNotFoundError: '/home/pcl/txk/x/sandbox/legal_document/legal_files/final_version'")=='missing_task_artifact'
    assert verifier_exception_kind('Traceback\nAssertionError: missing output')=='goal_assertion_failed'

def test_dependency_failure_is_infrastructure():
    assert verifier_exception_kind("Traceback\nModuleNotFoundError: No module named psycopg2")=='infrastructure_exception'
    assert verifier_exception_kind('')=='none'
