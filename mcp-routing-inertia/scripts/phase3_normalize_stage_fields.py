"""Freeze stage diagnostic fields before inference; preserve original query verbatim."""
import json
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from routing_inertia.phase3.llm_jobs import h,write_jobs
folder=root/'data/processed/phase3/progress8b'
jobs={x['job_id']:x for x in map(json.loads,(folder/'stage30_top10.jsonl').read_text().splitlines())};meta=json.loads((folder/'local_evaluation_metadata.json').read_text());tasks=json.loads((root/'data/processed/atlas_tasks.json').read_text(encoding='utf8'))
final=[];updated=[]
for record in meta:
    job=dict(jobs[record['job_id']]);messages=[dict(m) for m in job['messages']];payload=json.loads(messages[1]['content']);original=tasks[record['task_id']]['user_query']
    assert payload['original_user_task'].startswith(original)
    payload['completed_history_data']=payload['original_user_task'][len(original):].strip();payload['original_user_task']=original
    messages[1]['content']=json.dumps(payload,ensure_ascii=False);job['messages']=messages;job.pop('job_id');job['job_id']=h(job);final.append(job)
    updated.append(dict(record,job_id=job['job_id']))
write_jobs(folder/'stage30_top10_fields_v2.jsonl',final);(folder/'local_evaluation_metadata_v2.json').write_text(json.dumps(updated,indent=2))
(folder/'field_protocol_v2.json').write_text(json.dumps(dict(evaluation_rows=len(final),rule='Original user task verbatim; appended visible-state/identity text goes into completed_history_data. All variants fixed before inference. Plannedv1inputsnotrun.',labels_remain_local=True),indent=2))
print('Frozen stage jobs',len(final))
