"""Read-only post-run full model-byte verification against frozen public manifests."""
import hashlib,json,time
from pathlib import Path
B=Path.home()/'txk';P=B/'projects/mcp-routing-inertia/phase4';rows=[];started=time.time()
for model in [B/'models/qwen/qwen3-8b',B/'models/other-models/mistral7b-v03']:
 manifest=model/'download_manifest.json';items=json.loads(manifest.read_text());assert isinstance(items,list)
 for entry in items:
  f=(model/entry['path']).resolve();assert f.is_relative_to(model.resolve());expected=entry['sha256'];size=entry.get('bytes',entry.get('size'));actual=hashlib.file_digest(f.open('rb'),'sha256').hexdigest();assert actual==expected and f.stat().st_size==size
  rows.append(dict(model=model.name,path=entry['path'],bytes=size,sha256=actual))
(P/'reports/model_integrity_postrun.json').write_text(json.dumps(dict(status='passed',files=len(rows),bytes=sum(r['bytes'] for r in rows),elapsed=time.time()-started,entries=rows),indent=2));print('Actual complete model bytes verified',len(rows),flush=True)
