"""Inspect public-data lengths only; no tool contents printed or executed."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1];folder=root/'data/raw/phase3/external_candidates/TokenWasteGroup__DynamicMCPBench'
spec=next(x for x in map(json.loads,(folder/'specs.jsonl').read_text(encoding='utf8').splitlines()) if x['task_id']=='afcb689f-bbc9-486f-b893-de4261641e78')
for line in (folder/'traces.jsonl').open(encoding='utf8'):
    trace=json.loads(line)
    if trace['trace_id']!=spec['source_trace_id']:continue
    print(json.dumps(dict(task=spec['task_id'],calls=len(trace['steps']),query_chars=len(spec['prompt']),
        lengths=[dict(step=x['step_id'],tool=x['tool_name'],arguments_chars=len(json.dumps(x['arguments'],ensure_ascii=False,separators=(',',':'))),observation_chars=len(json.dumps(x['result'],ensure_ascii=False,separators=(',',':')))) for x in trace['steps']]),indent=2));break
