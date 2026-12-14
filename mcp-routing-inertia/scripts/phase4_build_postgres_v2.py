"""Build vendor-verified PostgreSQL source inside PhaseIV only; no sudo/global install."""
import hashlib,json,os,subprocess,tarfile,time
from pathlib import Path
p=Path.home()/'txk/projects/mcp-routing-inertia/phase4';root=p/'runtime';root.mkdir(exist_ok=True);manifest=json.loads((p/'configs/postgres_source_manifest.json').read_text());archive=p/'assets'/manifest['url'].split('/')[-1];assert hashlib.file_digest(archive.open('rb'),'sha256').hexdigest()==manifest['sha256'];source=root/f"postgresql-{manifest['version']}";prefix=root/'pgsql17_v2';assert source.exists() and not prefix.exists();build=root/'pg_build_v2';build.mkdir()
env=dict(os.environ,TMPDIR=str(Path.home()/'txk/tmp'),PYTHONDONTWRITEBYTECODE='1')
log=p/'logs/postgres_build_v2.log'
with log.open('wb') as output:
 for command in [[str(source/'configure'),f'--prefix={prefix}','--without-readline','--without-icu'],['make','-j4'],['make','install']]:
  result=subprocess.run(command,cwd=build,env=env,stdout=output,stderr=subprocess.STDOUT)
  if result.returncode:(p/'reports/postgres_build_status_v2.json').write_text(json.dumps(dict(status='failed',command=command,returncode=result.returncode)));raise RuntimeError('Project-onlybuildfailed;logretained')
result=subprocess.run([str(prefix/'bin/postgres'),'--version'],capture_output=True,text=True,check=True);(p/'reports/postgres_build_status_v2.json').write_text(json.dumps(dict(status='completed',version=result.stdout.strip(),prefix=str(prefix),source_sha256=manifest['sha256'],time=time.time()),indent=2));print(result.stdout,flush=True)
