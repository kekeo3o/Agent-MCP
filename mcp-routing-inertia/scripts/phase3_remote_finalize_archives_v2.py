"""Finalize only this project's completed runs; never stop unrelated processes."""
import hashlib,json,os,signal,shutil,subprocess,tarfile,time
from pathlib import Path
p=Path.home()/'txk/projects/mcp-routing-inertia/phase3';done=set();
if (p/'reports/mistral_archive_completed.json').exists():done.add('mistral')
def dump(path,value):path.write_text(json.dumps(value,indent=2))
def archive(source,target,exclude_sandbox=False):
    assert not target.exists()
    with tarfile.open(target,'w:gz') as tar:
        for item in source.rglob('*'):
            relative=item.relative_to(source)
            if exclude_sandbox and 'sandbox' in relative.parts:continue
            assert not item.is_symlink(),'Links are never archived'
            if item.is_file():tar.add(item,arcname=str(relative),recursive=False)
    return dict(path=str(target),bytes=target.stat().st_size,sha256=hashlib.file_digest(target.open('rb'),'sha256').hexdigest())
while len(done)<2:
    if 'mistral' not in done:
        status=p/'reports/mistral_pipeline_status.json'
        if status.exists() and json.loads(status.read_text())['stage']=='completed':
            record=archive(p/'results/exp15/mistral7b_v03',p/'reports/mistral7b_all_raw_v1.tar.gz')
            dump(p/'reports/mistral_archive_completed.json',record);done.add('mistral')
    if 'agent' not in done:
        run=p/'results/exp17/qwen8b_native_public10_v3';complete=run/'completion.json'
        if complete.exists() and len(list((run/'trials').glob('*/result.json')))==50 and all((run/f'parallel_worker_gpu{gpu}_completed.json').exists() for gpu in [1,2,3,4]):
            for name in ['qwen8b_native_smoke_v3','qwen8b_native_public10_v3']:
                source=p/'results/exp17'/name
                for trial in (source/'trials').iterdir():
                    if not (trial/'result.json').exists():continue
                    result=json.loads((trial/'result.json').read_text());allowed=trial/'sandbox'/result['task_id'].split('/')[0];initial=json.loads((trial/'initial_file_hashes.json').read_text());current={};changed=[]
                    for f in allowed.rglob('*'):
                        assert not f.is_symlink()
                        if not f.is_file():continue
                        relative=str(f.relative_to(allowed));checksum=hashlib.file_digest(f.open('rb'),'sha256').hexdigest();current[relative]=checksum
                        if initial.get(relative)!=checksum:
                            target=trial/'final_changed_files'/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(f,target);changed.append(dict(path=relative,bytes=f.stat().st_size,sha256=checksum))
                    dump(trial/'final_state_manifest.json',dict(all_file_hashes=current,changed_files=changed,deleted_initial_files=sorted(set(initial)-set(current))))
            records=[json.loads(file.read_text()) for file in (run/'trials').glob('*/result.json')]
            assert len({(r['task_id'],r['condition']) for r in records})==50
            dump(run/'parallel_per_sample_results.json',records)
            dump(run/'parallel_completion.json',dict(status='completed',completed_trials=50,planned_trials=50,policy='Aggregation of actual unique trial results; coordinator skipped in-progress claims, never repeated model generations or reset partial files'))
            for gpu in [1,2,3,4]:
                service=p/f'results/exp17/qwen8b_native_executor_v3_gpu{gpu}';pid=json.loads((service/'ready.json').read_text())['pid'];cmd=Path(f'/proc/{pid}/cmdline')
                if cmd.exists():
                    assert b'native_executor_v3_replica.py' in cmd.read_bytes(),'Refuse changed replica PID'
                    os.kill(pid,signal.SIGTERM)
            service=p/'results/exp17/qwen8b_native_executor_v3';pid=json.loads((service/'ready.json').read_text())['pid'];cmd=Path(f'/proc/{pid}/cmdline')
            if cmd.exists():
                assert b'phase3_remote_native_executor_server.py' in cmd.read_bytes(),'Refuse changed PID'
                os.kill(pid,signal.SIGTERM)
            dump(p/'reports/native_executor_v3_stopped.json',dict(pid=pid,reason='All fixed native-protocol trials completed; own verified service only',time=time.time()))
            target=p/'reports/agent_native_v3_all_raw.tar.gz';assert not target.exists()
            with tarfile.open(target,'w:gz') as tar:
                for name in ['qwen8b_native_smoke_v3','qwen8b_native_public10_v3','qwen8b_native_executor_v3']+[f'qwen8b_native_executor_v3_gpu{gpu}' for gpu in [1,2,3,4]]:
                    source=p/'results/exp17'/name
                    for item in source.rglob('*'):
                        relative=item.relative_to(source)
                        if 'sandbox' in relative.parts:continue
                        assert not item.is_symlink()
                        if item.is_file():tar.add(item,arcname=str(Path(name)/relative),recursive=False)
            dump(p/'reports/native_agent_archive_completed.json',dict(path=str(target),bytes=target.stat().st_size,sha256=hashlib.file_digest(target.open('rb'),'sha256').hexdigest()));done.add('agent')
    dump(p/'reports/final_archives_status.json',dict(done=sorted(done),time=time.time()))
    if len(done)<2:time.sleep(15)
