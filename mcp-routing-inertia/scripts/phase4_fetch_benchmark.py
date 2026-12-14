"""Fetch pinned public benchmark source for review; never execute fetched code."""
import concurrent.futures,hashlib,json,time,urllib.request
from pathlib import Path
root=Path(__file__).resolve().parents[1];prior=root/'data/metadata/phase3/external/eval-sys__mcpmark';rev=json.loads((prior/'commit.json').read_text())['sha'];tree=json.loads((prior/'tree.json').read_text())['tree'];base=root/'data/raw/phase4/mcpmark';base.mkdir(parents=True,exist_ok=True)
paths=[r['path'] for r in tree if r['path'].startswith(('tasks/filesystem/standard/','tasks/postgres/','src/mcp_services/postgres/','src/mcp_services/filesystem/')) and r['path'].endswith(('meta.json','description.md','verify.py','.py'))]
paths+=['docs/mcp/postgres.md','docs/mcp/filesystem.md']
def fetch(path):
 target=base/path;assert '..' not in Path(path).parts;target.parent.mkdir(parents=True,exist_ok=True);url=f'https://raw.githubusercontent.com/eval-sys/mcpmark/{rev}/{path}'
 if not target.exists():
  for attempt in range(3):
   try:
    with urllib.request.urlopen(url,timeout=35) as response:data=response.read()
    target.write_bytes(data);break
   except Exception as exc:
    if attempt==2:return dict(path=path,url=url,error=repr(exc))
    time.sleep(2)
 return dict(path=path,url=url,revision=rev,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),bytes=target.stat().st_size)
rows=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
 for row in pool.map(fetch,paths):rows.append(row)
(root/'reports/phase4/mcpmark_source_manifest.json').write_text(json.dumps(rows,indent=2));print(dict(files=len(rows),errors=[r for r in rows if 'error' in r]))
