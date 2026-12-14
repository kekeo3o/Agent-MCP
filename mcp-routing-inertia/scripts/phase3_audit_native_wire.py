"""Verify actual native executor/client responses and exact producer source bytes."""
from pathlib import Path
from collections import Counter
import hashlib,json

def run():
 root=Path(__file__).resolve().parents[1];base=root/'results/phase3/exp17';server=[];client=[];hashes=[]
 def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
 for gpu in range(5):
  folder=base/('qwen8b_native_executor_v3'+(f'_gpu{gpu}' if gpu else ''));cfg=json.loads((folder/'run_config.json').read_text());snapshot=root/('reports/phase3/source_snapshots/native_executor_v3_replica.py' if gpu else 'scripts/phase3_remote_native_executor_server.py');hashes.append(dict(gpu=gpu,source_matches=hashlib.sha256(snapshot.read_bytes()).hexdigest()==cfg['script_sha256']))
  for line in (folder/'requests.jsonl').read_text(encoding='utf8').splitlines():
   row=json.loads(line);server.append((digest(row['request']),digest(row['response'])))
 for name in ['qwen8b_native_smoke_v3','qwen8b_native_public10_v3']:
  for file in (base/name).glob('trials/*/model_outputs.jsonl'):
   for line in file.read_text(encoding='utf8').splitlines():
    row=json.loads(line)
    if 'raw_response' in row:client.append((digest(row['payload']),digest(row['raw_response'])))
 events=[json.loads(line) for file in (base/'qwen8b_native_public10_v3').glob('parallel_worker_gpu?.jsonl') for line in file.read_text().splitlines()]
 result=dict(server_responses=len(server),client_responses=len(client),request_response_multisets_identical=Counter(server)==Counter(client),producer_sources=hashes,worker_existing_claim_skips=sum(r['status']=='existing_claim_skipped_without_retry' for r in events),worker_claim_or_execution_errors=[r for r in events if r['status']=='claim_collision_or_execution_error_preserved'])
 (root/'reports/phase3/native_model_wire_integrity.json').write_text(json.dumps(result,indent=2));assert result['request_response_multisets_identical'] and all(r['source_matches'] for r in hashes);print(result)
 return result
if __name__=='__main__':run()
