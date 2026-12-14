"""Read retained old sandbox states into PhaseIV sidecars, without changing old results."""
import hashlib,json,shutil,tarfile,time
from pathlib import Path
p=Path.home()/'txk/projects/mcp-routing-inertia';old=p/'phase3/results/exp17/qwen17_public10_v1';out=p/'phase4/results/exp21_retained_states/v1';assert not out.exists();out.mkdir(parents=True)
for trial in sorted((old/'trials').iterdir()):
 result=json.loads((trial/'result.json').read_text());initial=json.loads((trial/'initial_file_hashes.json').read_text());allowed=trial/'sandbox'/result['task_id'].split('/')[0];target=out/trial.name;target.mkdir();record=dict(trial_id=trial.name,task_id=result['task_id'],captured_unix=time.time(),state_timing='Retained sandbox read duringPhaseIV, not contemporaneous completion snapshot',source_result_sha256=hashlib.sha256((trial/'result.json').read_bytes()).hexdigest(),missing_retained_sandbox=not allowed.exists(),all_file_hashes={},changed_files=[],deleted_initial_files=[])
 if allowed.exists():
  for file in allowed.rglob('*'):
   assert not file.is_symlink(),'Do not follow old-state links'
   if not file.is_file():continue
   assert file.resolve().is_relative_to(allowed.resolve());relative=str(file.relative_to(allowed));checksum=hashlib.file_digest(file.open('rb'),'sha256').hexdigest();record['all_file_hashes'][relative]=checksum
   if initial.get(relative)!=checksum:
    copy=target/'changed_files'/relative;copy.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(file,copy);record['changed_files'].append(dict(path=relative,sha256=checksum,bytes=file.stat().st_size))
  record['deleted_initial_files']=sorted(set(initial)-set(record['all_file_hashes']))
 (target/'state.json').write_text(json.dumps(record,indent=2))
archive=p/'phase4/reports/retained_v1_states.tar.gz'
with tarfile.open(archive,'w:gz') as tar:
 for file in out.rglob('*'):
  if file.is_file():tar.add(file,arcname=str(file.relative_to(out)),recursive=False)
(p/'phase4/reports/retained_v1_states_manifest.json').write_text(json.dumps(dict(bytes=archive.stat().st_size,sha256=hashlib.file_digest(archive.open('rb'),'sha256').hexdigest(),trials=len(list(out.iterdir()))),indent=2))
print('Read retained states; old tree never written',flush=True)
