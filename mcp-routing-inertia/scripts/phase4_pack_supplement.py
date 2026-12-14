"""Immutable supplement: completed stop-feedback/regression and engineering evidence."""
import hashlib,json,tarfile
from pathlib import Path
P=Path.home()/'txk/projects/mcp-routing-inertia/phase4';assert json.loads((P/'reports/exp21_stopfeedback_status.json').read_text())['stage']=='development_completed';assert json.loads((P/'reports/regression_completion.json').read_text())['status']=='completed';archive=P/'reports/exp21_supplement_v1.tar.gz';assert not archive.exists();folders=[]
for pattern in ['qwen8b_dev_stopfeedback*','qwen8b_regression*']:folders+=list((P/'results/exp21_baseline').glob(pattern))
for pattern in ['native8b_stopfeedback*','regnative8b*']:folders+=list((P/'results/exp21_executor_services').glob(pattern))
folders.append(P/'results/exp21_engineering/uppercase_relative_v1')
with tarfile.open(archive,'w:gz') as tar:
 for folder in folders:
  for file in folder.rglob('*'):
   assert not file.is_symlink()
   if file.is_file():tar.add(file,arcname=str(file.relative_to(P)),recursive=False)
 for file in [P/'reports/exp21_stopfeedback_status.json',P/'reports/regression_completion.json',P/'reports/regression_services.json',P/'reports/postgres_build_status_v2.json']:tar.add(file,arcname=str(file.relative_to(P)),recursive=False)
(P/'reports/exp21_supplement_archive.json').write_text(json.dumps(dict(bytes=archive.stat().st_size,sha256=hashlib.file_digest(archive.open('rb'),'sha256').hexdigest()),indent=2))
