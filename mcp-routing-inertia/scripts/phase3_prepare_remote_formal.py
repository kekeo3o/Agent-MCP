"""Combine frozen label-free panels for task-consistent replica assignment."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
folder = root/'data/processed/phase3/llm'
sources = [folder/'common300_top10.jsonl', folder/'extension200_top10.jsonl']
content = ''.join(path.read_text(encoding='utf8').rstrip()+'\n' for path in sources)
jobs = [json.loads(line) for line in content.splitlines()]
assert len(jobs) == 4000
seen = {}
for job in jobs:
    if job['job_id'] in seen:
        assert seen[job['job_id']] == job
    seen[job['job_id']] = job
(folder/'formal500_top10.jsonl').write_text(content, encoding='utf8')
(root/'reports/phase3/formal500_input_manifest.json').write_text(json.dumps(dict(
    source_files=[dict(path=str(path.relative_to(root)), sha256=hashlib.sha256(path.read_bytes()).hexdigest()) for path in sources],
    evaluation_rows=len(jobs), unique_inputs=len(seen), label_policy='Only frozen inference messages and candidate IDs; no evaluation metadata uploaded'), indent=2))
print(len(jobs), 'evaluation rows;', len(seen), 'unique inputs')
