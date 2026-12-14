"""Print field shapes only; do not expose arbitrary trace contents or credentials."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def shape(value,depth=0):
    if depth>8:return type(value).__name__
    if isinstance(value,dict):return {k:shape(v,depth+1) for k,v in list(value.items())[:24]}
    if isinstance(value,list):return dict(type='list',length=len(value),first=shape(value[0],depth+1) if value else None)
    return type(value).__name__
folder=root/'data/raw/phase3/external_candidates'
for path in [folder/'Shuibai12138__mcp-universe-trajectories/trajectories/financial_analysis_0001.json',folder/'TokenWasteGroup__DynamicMCPBench/specs.jsonl',folder/'TokenWasteGroup__DynamicMCPBench/traces.jsonl']:
    if not path.exists():continue
    if path.suffix=='.jsonl':
        with path.open(encoding='utf8') as stream:data=json.loads(next(stream))
    else:data=json.loads(path.read_text(encoding='utf8'))
    print(str(path.relative_to(root)),json.dumps(shape(data),ensure_ascii=True),flush=True)
