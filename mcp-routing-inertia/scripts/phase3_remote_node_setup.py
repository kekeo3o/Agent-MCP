"""Project-local official Node runtime; SHA256 verified before extraction."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile
import urllib.request

root=Path.home()/'txk';envroot=root/'projects/mcp-routing-inertia/environments';cache=root/'cache/node';cache.mkdir(parents=True,exist_ok=True)
name='node-v22.16.0-linux-x64.tar.xz';base='https://nodejs.org/dist/v22.16.0/'
for filename in ['SHASUMS256.txt',name]:
    p=cache/filename
    if not p.exists():
        with urllib.request.urlopen(base+filename,timeout=60) as r,p.open('wb') as f:
            while data:=r.read(1024*1024):f.write(data)
expected=next(l.split()[0] for l in (cache/'SHASUMS256.txt').read_text().splitlines() if l.endswith('  '+name))
with (cache/name).open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==expected
target=envroot/'node-v22.16.0-linux-x64'
if not target.exists():
    with tarfile.open(cache/name) as archive:
        for item in archive.getmembers():
            if not (envroot/item.name).resolve().is_relative_to(envroot.resolve()):raise ValueError('Archive path traversal')
            if item.islnk() or item.issym():
                dest=(envroot/item.name).parent/item.linkname
                if not dest.resolve().is_relative_to(envroot.resolve()):raise ValueError('Archive link escapes environment')
        archive.extractall(envroot,filter='data')
npmroot=envroot/'filesystem-server';npmroot.mkdir(exist_ok=True)
env={k:v for k,v in os.environ.items() if k in ['HOME','PATH','LANG','LC_ALL','TMPDIR']};env['PATH']=str(target/'bin')+os.pathsep+env.get('PATH','');env['npm_config_cache']=str(root/'cache/npm');env['TMPDIR']=str(root/'tmp')
subprocess.run([str(target/'bin/npm'),'install','--ignore-scripts','--save-exact','@modelcontextprotocol/server-filesystem@2025.8.21'],cwd=npmroot,env=env,check=True)
(root/'projects/mcp-routing-inertia/phase3/reports/node_runtime.json').write_text(json.dumps(dict(version='v22.16.0',source=base+name,sha256=expected,node=str(target/'bin/node'),server=str(npmroot/'node_modules/@modelcontextprotocol/server-filesystem/dist/index.js')),indent=2))
print('Project-local Node/filesystem server ready',flush=True)
