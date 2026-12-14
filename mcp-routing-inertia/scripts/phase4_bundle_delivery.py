"""Bundle new research artifacts only; exclude credentials, caches and large weights."""
import hashlib,json,tarfile
from pathlib import Path
R=Path(__file__).resolve().parents[1];O=R/'.cache/phase4/local_analysis_delivery_v1.tar.gz';assert not O.exists();files=set()
for folder in ['reports/phase4','plots/phase4','routing_inertia/phase4','data/processed/phase4','results/phase4/exp19/analysis_v1','results/phase4/exp19/case_review_v1','results/phase4/exp21_audit/raw150_v2','results/phase4/exp21_analysis','results/phase4/exp20/natural_visibility_v1','results/phase4/exp20_l1/analysis_v1']:
 files.update(p for p in (R/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
for pattern in ['scripts/phase4*.py','configs/phase4*.json','tests/test_phase4*.py','requirements-phase4*','PHASE_IV.md']:files.update(R.glob(pattern))
with tarfile.open(O,'w:gz') as tar:
 for p in sorted(files):
  assert not p.is_symlink() and p.resolve().is_relative_to(R.resolve());assert p.name not in ['.env','id_rsa','id_ed25519'];tar.add(p,arcname=str(p.relative_to(R)),recursive=False)
manifest=dict(files=len(files),bytes=O.stat().st_size,sha256=hashlib.file_digest(O.open('rb'),'sha256').hexdigest(),scope='NewPhaseIVcode/configs/reports/plots/derivedanalyses. Publicderiveddataonly; no credentials/cache/modelweights/oldPhaseI-III files. RawDGXtrialsalreadyremainbothremoteandlocal.')
(R/'reports/phase4/local_analysis_delivery_manifest.json').write_text(json.dumps(manifest,indent=2));print(json.dumps(manifest))
