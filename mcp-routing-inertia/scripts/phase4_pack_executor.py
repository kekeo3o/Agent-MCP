"""Snapshot completed PhaseIV trials, service traces and final states for local audit."""
import hashlib,json,tarfile
from pathlib import Path
P=Path.home()/'txk/projects/mcp-routing-inertia/phase4';status=json.loads((P/'reports/exp21_development_status.json').read_text());assert status['stage']=='development_completed'
archive=P/'reports/exp21_native8b_development_v1.tar.gz';assert not archive.exists()
folders=[P/'results/exp21_baseline',P/'results/exp21_engineering',P/'results/exp21_executor_services']
with tarfile.open(archive,'w:gz') as tar:
 for folder in folders:
  for file in folder.rglob('*'):
   assert not file.is_symlink(),'Unexpected link in own experiment results'
   if file.is_file():tar.add(file,arcname=str(file.relative_to(P)),recursive=False)
 for file in [P/'reports/exp21_development_status.json',P/'reports/exp21_services.json',P/'logs/executor_pipeline_v1.log']:
  if file.parts[-2]=='logs':continue
  tar.add(file,arcname=str(file.relative_to(P)),recursive=False)
manifest=dict(bytes=archive.stat().st_size,sha256=hashlib.file_digest(archive.open('rb'),'sha256').hexdigest(),scope='All40formal development trials, own final sandboxes, complete raw model/service/MCP traces; no holdout',status=status)
(P/'reports/exp21_native8b_archive.json').write_text(json.dumps(manifest,indent=2));print(json.dumps(manifest),flush=True)
