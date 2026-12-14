"""Download official public task templates with the documented curl method."""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile
root=Path.home()/'txk';base=root/'datasets/external-benchmarks/mcpmark';base.mkdir(parents=True,exist_ok=True)
bundle=base/'tasks_bundle.zip';tasks=base/'tasks_public'
with zipfile.ZipFile(bundle) as z:
    for n in z.namelist():
        if not (tasks/n).resolve().is_relative_to(tasks.resolve()):raise ValueError('Task archive escape')
    z.extractall(tasks)
manifest=[]
for category in ['file_context','file_property','folder_structure','legal_document','papers','student_database']:
    p=base/(category+'.zip');url='https://storage.mcpmark.ai/filesystem/'+category+'.zip'
    if not p.exists():
        result=subprocess.run(['curl','-fL','--connect-timeout','10','--max-time','180',url,'-o',str(p)+'.partial'],capture_output=True,text=True)
        if result.returncode:
            manifest.append(dict(category=category,url=url,error=result.stderr));continue
        Path(str(p)+'.partial').replace(p)
    if not zipfile.is_zipfile(p):raise ValueError('Not a public ZIP template')
    with p.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    manifest.append(dict(category=category,url=url,bytes=p.stat().st_size,sha256=sha,path=str(p)))
    print('template',category,p.stat().st_size,flush=True)
(base/'template_manifest.json').write_text(json.dumps(manifest,indent=2))
print('Available public categories',sum('error' not in x for x in manifest),flush=True)
