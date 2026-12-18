"""Synthetic-only tests for the report layer. No access to the live controller."""
import json
from . import finish

def test_accounting_uses_token_sum_and_separate_coverage(tmp_path,monkeypatch):
    monkeypatch.setattr(finish,'HERE',tmp_path)
    (tmp_path/'redacted'/'requests').mkdir(parents=True)
    monkeypatch.setattr(finish.projection,'mapping',lambda root:dict(files={
        'requests/'+x.name:{} for x in (root/'redacted'/'requests').glob('*.json')}))
    logs=[]
    for idx,m in enumerate(finish.MODELS):
        rid=f'test{idx}-0-0'
        logs.extend([dict(event='reserve',model=m,rid=rid,kind='M1',time='2026-12-18T01:00:00+00:00'),
                     dict(event='return',rid=rid,status=200,usage={'total_tokens':111} if idx else None,
                          seconds=1.,time='2026-12-18T01:00:01+00:00')])
        (tmp_path/'redacted'/'requests'/(rid+'.json')).write_text('{}')
    (tmp_path/'ledger.jsonl').write_text(''.join(json.dumps(x)+'\n' for x in logs))
    (tmp_path/'commands.jsonl').write_text('{"action":"resume"}\n')
    (tmp_path/'progress.jsonl').write_text('{"new_requests":0,"remaining":0,"space":{"project":1234,"system":1234}}\n')
    check=dict(reserved=4,reported_total_tokens=3,usage_supplied=3,tokens={'total_tokens':333})
    u=finish.operations([dict(started=1,module='M1',error='') for _ in range(4)],
        dict(http=dict(peak_open_reservations=1,usage=dict(all=check))))
    assert u['tokens']==333 and u['reported']==3 and u['resume_zero']
