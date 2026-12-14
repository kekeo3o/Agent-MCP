"""Install each exact cached dependency offline; report only missing wheels."""
import json
import os
from pathlib import Path
import re
import subprocess

root = Path.home()/'txk'
project = root/'projects/mcp-routing-inertia'
phase = project/'phase3'
lines = (phase/'configs/requirements-lock.txt').read_text().splitlines()
requirements = [line.strip() for line in lines if re.fullmatch(r'[A-Za-z0-9_-]+==[^ ;]+', line.strip())]
records = []
env = dict(os.environ, UV_CACHE_DIR=str(root/'cache/uv'), TMPDIR=str(root/'tmp'))
for requirement in requirements:
    result = subprocess.run([str(project/'environments/uv'), 'pip', 'install', '--offline', '--no-deps',
                             '--python', str(project/'environments/phase3/bin/python'), requirement],
                            capture_output=True, text=True, env=env)
    records.append(dict(requirement=requirement, returncode=result.returncode, stdout=result.stdout, stderr=result.stderr))
    (phase/'reports/dependency_cache_reuse.json').write_text(json.dumps(records, indent=2))
    print(requirement, result.returncode, flush=True)
(phase/'reports/missing_cached_dependencies.json').write_text(json.dumps([x['requirement'] for x in records if x['returncode']], indent=2))
