"""Preserve actual changed sandbox files without duplicating unchanged public templates."""
import hashlib
import json
from pathlib import Path
import shutil
root=Path.home()/'txk/projects/mcp-routing-inertia/phase3/results/exp17'
for name in ['qwen8b_public10_v2','qwen8b_smoke_v1','qwen8b_smoke_v2']:
    run=root/name;complete=json.loads((run/'completion.json').read_text());assert complete['status']=='completed'
    for trial in (run/'trials').iterdir():
        result=json.loads((trial/'result.json').read_text());category=result['task_id'].split('/')[0];allowed=trial/'sandbox'/category
        initial=json.loads((trial/'initial_file_hashes.json').read_text());current={};changed=[];destination=trial/'final_changed_files'
        for source in allowed.rglob('*'):
            if source.is_symlink():raise ValueError('Unexpected symlink in sandbox')
            if not source.is_file():continue
            assert source.resolve().is_relative_to(allowed.resolve())
            relative=str(source.relative_to(allowed))
            with source.open('rb') as stream:checksum=hashlib.file_digest(stream,'sha256').hexdigest()
            current[relative]=checksum
            if initial.get(relative)!=checksum:
                target=(destination/relative).resolve();assert target.is_relative_to(destination.resolve())
                target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
                changed.append(dict(path=relative,bytes=source.stat().st_size,sha256=checksum))
        (trial/'final_state_manifest.json').write_text(json.dumps(dict(all_file_hashes=current,changed_files=changed,deleted_initial_files=sorted(set(initial)-set(current)),
            policy='Actual final file state; unchanged public files identified by original hashes; all changed file bytes copied'),indent=2))
    print('SNAPSHOT',name,flush=True)
