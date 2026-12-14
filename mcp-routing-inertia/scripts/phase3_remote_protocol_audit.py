"""Check actual inference infrastructure/output structure without reference labels."""
import collections
import json
from pathlib import Path
import statistics

root = Path.home()/'txk/projects/mcp-routing-inertia/phase3'
run = root/'results/exp15/qwen3_8b/protocol_smoke20_v1'
jobs = {x['job_id']: x for x in map(json.loads, (root/'configs/protocol_smoke20_batched_v2.jsonl').read_text().splitlines())}
raw = (run/'outputs.jsonl').read_bytes()
raw = raw[:raw.rfind(b'\n')+1]
rows = [json.loads(line) for line in raw.splitlines()]
counts = collections.defaultdict(collections.Counter)
for record in rows:
    job = jobs[record['job_id']]
    group = f"top{job['output_k']}_grammar{job['grammar']}"
    text = record['raw_output'].strip()
    if text.startswith('```') and text.endswith('```'):
        text = '\n'.join(text.splitlines()[1:-1])
    try:
        data = json.loads(text)
        ids = data['ranked_tool_ids']
        valid = isinstance(ids, list) and all(isinstance(x, str) for x in ids)
        valid = valid and len(ids) == job['output_k'] and len(set(ids)) == len(ids) and set(ids) <= set(job['allowed_ids'])
    except (ValueError, KeyError, TypeError):
        valid = False
    counts[group].update(attempts=1, valid=int(valid and not record.get('error')), inference_errors=int(bool(record.get('error'))))
payload = dict(completed_unique_payloads=len(rows), planned_unique_payloads=len(jobs),
    completed=(run/'completion.json').exists(), structure={key: dict(value) for key, value in counts.items()},
    max_prompt_tokens=max((x['prompt_tokens'] for x in rows), default=0),
    peak_memory_allocated=max((x['peak_memory_allocated'] for x in rows), default=0),
    median_amortized_latency_seconds=statistics.median(x['amortized_latency_seconds'] for x in rows) if rows else None,
    policy='Output-structure and infrastructure audit only; no reference labels or accuracy-based protocol selection')
(run/'protocol_audit.json').write_text(json.dumps(payload, indent=2))
print(json.dumps(payload))
