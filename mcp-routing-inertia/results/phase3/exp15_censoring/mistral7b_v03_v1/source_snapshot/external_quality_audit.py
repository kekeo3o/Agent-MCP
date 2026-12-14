"""Audit external catalog versions, timestamps, exclusions, and budget invariants."""
import collections
from datetime import datetime
import hashlib
import json
from pathlib import Path
import pandas as pd
from .common import ROOT,load,dump

def run():
    folder=ROOT/'data/raw/phase3/external_candidates/TokenWasteGroup__DynamicMCPBench';specs={x['source_trace_id']:x for x in map(json.loads,(folder/'specs.jsonl').read_text(encoding='utf8').splitlines())}
    rows=[];tool_variants=collections.defaultdict(set);servers=set();called_servers=set();spec_servers=set();counts=collections.Counter()
    for line in (folder/'traces.jsonl').open(encoding='utf8'):
        trace=json.loads(line)
        if trace['trace_id'] not in specs:continue
        called_servers.update(x['server_id'] for x in trace['steps']);spec_servers.update(specs[trace['trace_id']]['servers_used'])
        first=min((datetime.fromisoformat(x['started_at'].replace('Z','+00:00')) for x in trace['steps']),default=None)
        late=0;unknown=0
        for server in trace['servers']:
            observed=server.get('observed_at')
            if not observed:unknown+=1
            elif first and datetime.fromisoformat(observed.replace('Z','+00:00'))>first:late+=1
        tools=0;described=0
        for server,items in trace['tool_specs'].items():
            servers.add(server)
            for item in items:
                tools+=1;described+=bool(item.get('description'))
                fingerprint=hashlib.sha256(json.dumps(item,sort_keys=True,ensure_ascii=False).encode()).hexdigest();tool_variants[(server,item['name'])].add(fingerprint)
        rows.append(dict(task_id=specs[trace['trace_id']]['task_id'],trace_id=trace['trace_id'],servers=len(trace['tool_specs']),tools=tools,described_tools=described,
            calls=len(trace['steps']),late_server_observations=late,unknown_server_observations=unknown))
    out=ROOT/'results/phase3/exp16_dynamic/main_v3_resource_bound';frame=pd.DataFrame(rows);frame.to_csv(out/'source_task_profile.csv',index=False)
    excluded=load(out/'excluded_samples.json');counts.update(row['reason'] for row in excluded)
    results=pd.read_parquet(out/'per_sample_results.parquet');full=results[results.k=='All']
    assert (full.base_hit==1).all() and (full.history_hit==1).all() and (full.server_exclusion==0).all() and (full.harm==0).all()
    dump(out/'source_data_audit.json',dict(specs=len(specs),joined_traces=len(frame),logical_servers=len(servers),called_servers=len(called_servers),spec_servers_used=len(spec_servers),unique_server_tool_pairs=len(tool_variants),
        schema_variant_pairs=sum(len(value)>1 for value in tool_variants.values()),catalogue_occurrences=int(frame.tools.sum()),description_occurrences=int(frame.described_tools.sum()),
        late_server_observations=int(frame.late_server_observations.sum()),unknown_server_observations=int(frame.unknown_server_observations.sum()),
        exclusion_reasons=dict(counts),resource_excluded_tasks=len({row['task_id'] for row in excluded if row['reason']=='history_processing_resource_limit'}),
        all_budget_invariants_passed=True,adapter_name='server_id + :: + native tool_name is an unambiguous offline display key; not claimed to be native wire name',
        schema_policy='Per-trace true schemas retained; never merge differing definitions under one global tool ID; Dense cache keyed by actual document bytes',
        raw_record_policy='Reference successful calls, not uniquely correct next actions. Failed previous calls remain in actual visible prefix. Tool results never executed.'))
    print(json.dumps(load(out/'source_data_audit.json'),indent=2))
    return out
if __name__=='__main__':run()
