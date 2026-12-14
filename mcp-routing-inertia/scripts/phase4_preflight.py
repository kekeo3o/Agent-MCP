"""Read-only inventory and SHA preservation of existing research artifacts."""
from pathlib import Path
import hashlib,json,platform,shutil,subprocess,sys,time
root=Path(__file__).resolve().parents[1];out=root/'reports/phase4';manifest={}
for folder in ['results','reports','plots','data','routing_inertia','scripts','configs','tests']:
 for p in (root/folder).rglob('*'):
  if not p.is_file() or '__pycache__' in p.parts:continue
  rel=p.relative_to(root)
  if any(part=='phase4' for part in rel.parts) or p.name.startswith(('phase4','test_phase4')):continue
  with p.open('rb') as stream:checksum=hashlib.file_digest(stream,'sha256').hexdigest()
  manifest[str(rel)]=dict(bytes=p.stat().st_size,sha256=checksum)
for pattern in ['*.md','requirements*','*.py','pyproject.toml']:
 for p in root.glob(pattern):
  if p.is_file() and 'PHASE4' not in p.name:
   manifest[str(p.relative_to(root))]=dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
path=out/'prior_artifact_hashes.json';assert not path.exists();path.write_text(json.dumps(manifest,indent=2),encoding='utf8')
report=dict(time=time.time(),platform=platform.platform(),python=sys.version,executable=sys.executable,free_disk=shutil.disk_usage(root).free,prior_files=len(manifest),total_prior_bytes=sum(x['bytes'] for x in manifest.values()))
try:report['gpu']=subprocess.run(['nvidia-smi','--query-gpu=name,memory.total,memory.free,driver_version','--format=csv,noheader'],capture_output=True,text=True,timeout=20).stdout
except Exception as exc:report['gpu_error']=repr(exc)
(out/'local_preflight.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
