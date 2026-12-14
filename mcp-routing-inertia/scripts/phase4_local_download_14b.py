"""Verified public range download into a SINGLE copy; no old cache/model changes."""
import concurrent.futures,hashlib,json,os,re,subprocess,threading,time,shutil
from pathlib import Path
P=Path(__file__).resolve().parents[1];spec=json.loads((P/'configs/phase4_qwen14b_download.json').read_text());out=P/'.cache/phase4/qwen14b/weights';assert out.resolve().is_relative_to(P.resolve());out.mkdir(parents=True,exist_ok=True)
BLOCK=8*1024*1024;lock=threading.Lock();fds={};done={};jobs=[];journal=out/'range_journal.jsonl';status=P/'reports/phase4/qwen14b_local_download_status.json';parts=out/'transfer_parts';parts.mkdir(exist_ok=True)
def digest(p):
 with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
if journal.exists():
 for line in journal.read_text().splitlines():
  try:r=json.loads(line);done[(r['file'],r['index'])]=r
  except json.JSONDecodeError:raise RuntimeError('Partial journal line requires explicit recovery; no silent skip')
entries=spec['files'];remaining=sum(x['bytes'] for x in entries if not (out/x['path']).exists())
assert shutil.disk_usage(out).free>remaining+4*1024**3,'Insufficient headroom; no old files removed'
for x in entries:
 assert re.fullmatch(r'[A-Za-z0-9._-]+',x['path']);target=out/x['path']
 if target.exists():assert target.stat().st_size==x['bytes'] and digest(target)==x['sha256'];continue
 partial=out/(x['path']+'.download');fd=os.open(partial,os.O_RDWR|os.O_CREAT|getattr(os,'O_BINARY',0),0o600);fds[x['path']]=fd
 if os.fstat(fd).st_size==0:os.ftruncate(fd,x['bytes'])
 assert os.fstat(fd).st_size==x['bytes']
 for i in range((x['bytes']+BLOCK-1)//BLOCK):
  a=i*BLOCK;b=min(a+BLOCK,x['bytes']);prior=done.get((x['path'],i))
  if prior and hashlib.sha256((os.lseek(fd,a,os.SEEK_SET),os.read(fd,b-a))[1]).hexdigest()==prior['range_sha256']:continue
  jobs.append((x,i,a,b))
write_locks={name:threading.Lock() for name in fds}
def pread(fd,n,a):
 os.lseek(fd,a,os.SEEK_SET);return os.read(fd,n)
def pwrite(fd,data,a,name):
 with write_locks[name]:
  os.lseek(fd,a,os.SEEK_SET);return os.write(fd,data)
completed=0;errors=[];started=time.time()
def transfer(job):
 x,i,a,b=job;name=f'{x["path"]}.{i:05d}';temp=parts/(name+'.partial');headers=parts/(name+'.headers')
 command=['curl.exe','-fsSL','--connect-timeout','10','--max-time','90','--retry','2','--retry-delay','1','--max-filesize',str(BLOCK),'--range',f'{a}-{b-1}',x['url'],'-D',str(headers),'-o',str(temp)]
 result=subprocess.run(command,capture_output=True,text=True);ranges=re.findall(r'content-range:\s*bytes\s+(\d+)-(\d+)/(\d+)',headers.read_text(errors='replace').lower()) if headers.exists() else [];small=a==0 and x['bytes']<=BLOCK and not ranges
 assert result.returncode==0 and temp.stat().st_size==b-a and (small or tuple(map(int,ranges[-1]))==(a,b-1,x['bytes'])),dict(file=x['path'],part=i,error=result.stderr[-400:])
 data=temp.read_bytes();fd=fds[x['path']];assert pwrite(fd,data,a,x['path'])==len(data);os.fsync(fd);record=dict(file=x['path'],index=i,begin=a,end=b,range_sha256=hashlib.sha256(data).hexdigest())
 with lock:
  with journal.open('a') as f:f.write(json.dumps(record)+'\n');f.flush();os.fsync(f.fileno())
 assert temp.resolve().is_relative_to(parts.resolve());temp.unlink()
def update():status.write_text(json.dumps(dict(status='downloading',planned_new_ranges=len(jobs),completed_new_ranges=completed,failed=len(errors),elapsed=time.time()-started,errors=errors[-5:]),indent=2))
update()
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
 futures=[pool.submit(transfer,j) for j in jobs]
 for future in concurrent.futures.as_completed(futures):
  try:future.result();completed+=1
  except Exception as exc:errors.append(repr(exc))
  update()
  if completed%100==0:print('verified transferred ranges',completed,'/',len(jobs),'failures',len(errors),flush=True)
for fd in fds.values():os.close(fd)
if errors:raise RuntimeError('Preserved partial model and journal; some public requests failed')
manifest=[]
for x in entries:
 target=out/x['path'];partial=out/(x['path']+'.download');file=target if target.exists() else partial;assert file.stat().st_size==x['bytes'] and digest(file)==x['sha256'],'Official SHA mismatch'
 if x['git_oid']:
  data=file.read_bytes();assert hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==x['git_oid']
 if not target.exists():partial.replace(target)
 manifest.append(dict(repo=spec['repo'],revision=spec['revision'],**x))
(out/'download_manifest.json').write_text(json.dumps(manifest,indent=2));status.write_text(json.dumps(dict(status='completed',model=str(out),revision=spec['revision'],bytes=sum(x['bytes'] for x in entries),files=len(entries),elapsed=time.time()-started),indent=2));print('All official 14B files verified',flush=True)
