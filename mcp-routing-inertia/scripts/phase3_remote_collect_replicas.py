"""Collect one completed label-free panel from task-hashed replicas."""
import argparse
import hashlib
import json
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('--run',required=True);args=parser.parse_args()
root=Path.home()/'txk';run=Path(args.run).resolve();assert run.is_relative_to(root/'projects/mcp-routing-inertia/phase3/results')
workers=json.loads((run/'workers.json').read_text());records={}
for worker in workers:
    folder=run/f"gpu{worker['gpu']}"/'inference';assert json.loads((folder/'completion.json').read_text())['status']=='completed'
    for line in (folder/'outputs.jsonl').read_text().splitlines():
        row=json.loads(line);assert row['job_id'] not in records;records[row['job_id']]=row
out=run/'merged';assert not out.exists();out.mkdir()
(out/'outputs.jsonl').write_text(''.join(json.dumps(row,ensure_ascii=True)+'\n' for row in records.values()))
(out/'completion.json').write_text(json.dumps(dict(status='completed',unique_outputs=len(records),planned_evaluation_rows=sum(x['planned_evaluation_rows'] for x in workers))))
(out/'run_config.json').write_text(json.dumps(dict(source_run_config=json.loads((run/'run_config.json').read_text()),collector_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),indent=2))
(out/'execution.log').write_text('Merged only fully completed worker outputs; producer identity preserved.\n')
print('Collected',len(records),'actual unique outputs')
