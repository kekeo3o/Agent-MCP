"""Freeze public filesystem development/holdout before executor outputs exist."""
import ast,hashlib,json,tarfile,urllib.request,concurrent.futures,subprocess,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 base=ROOT/'data/raw/phase4/mcpmark';out=ROOT/'data/processed/phase4/executor';out.mkdir(parents=True,exist_ok=True)
 assert not (out/'manifest.json').exists(),'Immutable split'
 old=list((ROOT/'data/raw/phase3/mcpmark').rglob('verify.py'));oldhash={sha(p) for p in old};tasks=[];review=[];assets={}
 for verifier in sorted((base/'tasks/filesystem/standard').glob('*/*/verify.py')):
  text=verifier.read_text(encoding='utf8');tree=ast.parse(text);calls=[ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call)]
  blocked=[c for c in calls if c in {'eval','exec','compile','__import__','os.system','os.popen','pickle.load','pickle.loads'} or c.startswith(('subprocess.','requests.','urllib.request.','socket.','shutil.rmtree'))]
  imports=[n.module for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]+[a.name for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names]
  assert not blocked,(str(verifier),blocked)
  assert all((m or '').split('.')[0] in {'sys','pathlib','os','re','datetime','csv','typing','collections','hashlib','html'} for m in imports),imports
  # Reviewed public verifier is the only downloaded Python executed; fixture content never executed.
  meta=json.loads((verifier.parent/'meta.json').read_text(encoding='utf8'));category=verifier.parent.parent.name;name=verifier.parent.name
  review.append(dict(path=str(verifier.relative_to(ROOT)),sha256=sha(verifier),imports=imports,flagged_calls=blocked,review='AST exact callable review + stdlib-only imports; no fixture code execution'))
  if sha(verifier) in oldhash:continue
  record=dict(task_id=category+'/'+name,task_path=str(verifier.parent.relative_to(base)),category=category,verifier_sha256=sha(verifier),description_sha256=sha(verifier.parent/'description.md'),meta_sha256=sha(verifier.parent/'meta.json'),server='filesystem',server_count=1)
  tasks.append(record);assets[category]=meta['meta_data']['stateUrl']
 assert len(tasks)==30,len(tasks)
 # Deterministic round-robin categories: first ten development, remaining twenty holdout.
 groups={c:sorted([t for t in tasks if t['category']==c],key=lambda t:hashlib.sha256(('271828'+t['task_id']).encode()).hexdigest()) for c in assets}
 cats=sorted(groups,key=lambda c:hashlib.sha256(('271828'+c).encode()).hexdigest());ordered=[]
 while any(groups.values()):
  for c in cats:
   if groups[c]:ordered.append(groups[c].pop(0))
 dev=ordered[:10];holdout=ordered[10:];assert not {x['task_id'] for x in dev}&{x['task_id'] for x in holdout}
 cache=ROOT/'.cache/phase4/filesystem';cache.mkdir(parents=True,exist_ok=True)
 def fetch(item):
  category,url=item;assert url.startswith('https://storage.mcpmark.ai/filesystem/');p=cache/(category+'.zip')
  prior=ROOT/'data/raw/phase3/mcpmark'/(category+'.zip')
  if prior.exists():p=prior
  elif not p.exists():
   result=subprocess.run(['curl.exe','-fL','--connect-timeout','10','--max-time','180',url,'-o',str(p)+'.partial'],capture_output=True,text=True)
   if result.returncode:raise RuntimeError(result.stderr[-1500:])
   Path(str(p)+'.partial').replace(p)
  assert zipfile.is_zipfile(p),'Not a fixture ZIP'
  return dict(category=category,url=url,path=str(p.relative_to(ROOT)),sha256=sha(p),bytes=p.stat().st_size)
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:downloaded=list(pool.map(fetch,assets.items()))
 manifest=dict(seed=271828,selection='Hash-order roundrobin category, first10dev/rest20holdout; no model outcomes',development=dev,holdout=holdout,assets=downloaded,scope='30 new public standard filesystem tasks, single-server. Original10easy and identical verifier hashes excluded.',deviation='Planned20dev30holdout unavailable in presently compatible public filesystem pool. postgres-mcp requiresPython>=3.12, projectpins3.11. No bypass or SDKupgrade; report smaller panel and broad CIs. Gate6/10 exploratory engineering only; no holdout tuning.',verifier_review=review)
 (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
 with tarfile.open(cache/'executor_public_v1.tar.gz','w:gz') as tar:
  for t in tasks:
   for name in ['verify.py','description.md','meta.json']:tar.add(base/t['task_path']/name,arcname='tasks/'+t['category']+'/'+Path(t['task_path']).name+'/'+name)
  for a in downloaded:tar.add(ROOT/a['path'],arcname='assets/'+a['category']+'.zip')
  tar.add(out/'manifest.json',arcname='manifest.json')
 print(json.dumps(dict(tasks=len(tasks),dev=len(dev),holdout=len(holdout),bundle_sha256=sha(cache/'executor_public_v1.tar.gz'))))
if __name__=='__main__':main()
