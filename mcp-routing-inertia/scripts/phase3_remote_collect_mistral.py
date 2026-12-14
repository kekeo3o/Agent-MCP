"""Merge completed replica outputs without dropping shared evaluation inputs."""
import argparse
import hashlib
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--name', required=True)
args = parser.parse_args()
phase = Path.home()/'txk/projects/mcp-routing-inertia/phase3'
base = phase/'results/exp15/mistral7b_v03'
run = (base/args.name).resolve()
assert run.is_relative_to(base)
workers = json.loads((run/'workers.json').read_text())
outputs = {}
for worker in workers:
    folder = run/f"gpu{worker['gpu']}"/'inference'
    completed = json.loads((folder/'completion.json').read_text())
    assert completed['status'] == 'completed'
    for line in (folder/'outputs.jsonl').read_text().splitlines():
        record = json.loads(line)
        assert record['job_id'] not in outputs, 'A payload was routed to multiple workers'
        outputs[record['job_id']] = record
panels = [('common300_v1', 'common300_top10.jsonl'), ('extension200_v1', 'extension200_top10.jsonl')]
for name, source in panels:
    jobs_file = phase/'configs'/source
    jobs = [json.loads(line) for line in jobs_file.read_text().splitlines()]
    ids = list(dict.fromkeys(x['job_id'] for x in jobs))
    assert set(ids) <= outputs.keys()
    destination = base/name
    assert not destination.exists(), 'Immutable output destination exists'
    destination.mkdir()
    (destination/'outputs.jsonl').write_text(''.join(json.dumps(outputs[key], ensure_ascii=True)+'\n' for key in ids))
    (destination/'completion.json').write_text(json.dumps(dict(status='completed', completed=len(ids), total_unique_payloads=len(ids), planned_evaluation_rows=len(jobs))))
    (destination/'run_config.json').write_text(json.dumps(dict(source_parallel_run=str(run), workers=workers,
        input_sha256=hashlib.sha256(jobs_file.read_bytes()).hexdigest(), aggregator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        source_run_config=json.loads((run/'run_config.json').read_text())), indent=2))
    (destination/'execution.log').write_text('Merged completed unique responses from actual DGX replicas; original producer metadata preserved.\n')
(run/'completion.json').write_text(json.dumps(dict(status='completed', unique_outputs=len(outputs), panels=[x[0] for x in panels])))
print('Collected', len(outputs), 'unique real model responses')
