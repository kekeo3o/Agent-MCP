"""Outcome-independent schema audit before external routing experiment selection."""
import collections
import json
from pathlib import Path

root=Path(__file__).resolve().parents[1];folder=root/'data/raw/phase3/external_candidates/TokenWasteGroup__DynamicMCPBench'
counts=collections.Counter();steps=collections.Counter();sizes=[];menus=[];missing=[]
specs=[json.loads(line) for line in (folder/'specs.jsonl').read_text(encoding='utf8').splitlines()]
used={x['source_trace_id'] for x in specs}
for line in (folder/'traces.jsonl').open(encoding='utf8'):
    trace=json.loads(line);counts['traces']+=1;counts['used_traces']+=int(trace['trace_id'] in used)
    ids={(server,x['name']) for server,tools in trace['tool_specs'].items() for x in tools};menus.append(len(ids));sizes.append(len(trace['steps']))
    for step in trace['steps']:
        steps[(step.get('kind'),step.get('status'))]+=1
        if (step.get('server_id'),step.get('tool_name')) not in ids:missing.append(dict(trace_id=trace['trace_id'],step_id=step['step_id'],reason='called_tool_absent_from_menu'))
        if not step.get('started_at') or not step.get('ended_at'):counts['missing_timestamps']+=1
    counts['multi_server_traces']+=int(len(trace['tool_specs'])>1)
payload=dict(specs=len(specs),unique_spec_sources=len(used),counts=dict(counts),step_statuses={str(key):value for key,value in steps.items()},
    menu_min=min(menus),menu_max=max(menus),steps_min=min(sizes),steps_max=max(sizes),missing_called_tool_count=len(missing),missing_called_tools=missing[:20])
(root/'reports/phase3/dynamic_initial_profile.json').write_text(json.dumps(payload,indent=2));print(json.dumps(payload,indent=2))
