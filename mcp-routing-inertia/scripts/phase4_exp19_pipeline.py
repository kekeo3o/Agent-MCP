"""PhaseIV frozen Exp19: native-token audit, single-card smokes, bounded formal replicas."""
import collections,hashlib,json,os,shutil,subprocess,tarfile,time,signal
from pathlib import Path
p=Path.home()/'txk/projects/mcp-routing-inertia/phase4';project=p.parent;cfg=json.loads((p/'configs/phase4_frozen_v1.json').read_text());base=p/'results/exp19';base.mkdir(parents=True,exist_ok=True)
models={'qwen3_8b':dict(directory=Path.home()/'txk/models/qwen/qwen3-8b',python=project/'environments/phase3/bin/python'),'mistral7b_v03':dict(directory=Path.home()/'txk/models/other-models/mistral7b-v03',python=project/'environments/phase3-mistral/bin/python')}
def sha(path):
 with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def dump(path,value):Path(path).write_text(json.dumps(value,indent=2))
def status(stage,**kwargs):dump(p/'reports/exp19_status.json',dict(stage=stage,pid=os.getpid(),time=time.time(),**kwargs));print(stage,kwargs,flush=True)
def resource(gpus):
 result=subprocess.run(['nvidia-smi','--query-gpu=index,memory.used,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True);rows={int(line.split(',')[0]):list(map(int,line.split(',')[1:])) for line in result.stdout.splitlines()}
 for gpu in gpus:assert rows[gpu][0]<512 and rows[gpu][1]<10,f'AuthorizedGPU{gpu}currentlyoccupied;neverstopothers'
 return rows

def inference(slug,jobs,out,gpu):
 model=models[slug];out.mkdir(parents=True);config=dict(model_id={'qwen3_8b':'Qwen/Qwen3-8B','mistral7b_v03':'mistralai/Mistral-7B-Instruct-v0.3'}[slug],dtype='float16',context_length=cfg['context_length'],seed=0,cpu_threads=8,batch_size=cfg['batch_size'],physical_gpu=gpu,response_cache=str(p/'checkpoints/responses'))
 dump(out/'config.json',config);jobfile=out/'jobs.jsonl';jobfile.write_text(''.join(json.dumps(j,ensure_ascii=True)+'\n' for j in jobs));log=(out/'execution.log').open('wb');command=[str(model['python']),str(p/'scripts/phase4_infer.py'),'--model',str(model['directory']),'--jobs',str(jobfile),'--out',str(out/'inference'),'--config',str(out/'config.json')];proc=subprocess.Popen(command,cwd=p,env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(gpu),PYTHONDONTWRITEBYTECODE='1'),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
 return dict(model=slug,gpu=gpu,pid=proc.pid,out=str(out),command=command,planned_evaluation_rows=len(jobs))

def wait(workers,stage):
 deadline=time.time()+cfg['max_formal_wall_seconds']
 while True:
  if time.time()>deadline:
   status('resource_timeout',workers=workers)
   for w in workers:
    command=Path(f"/proc/{w['pid']}/cmdline")
    if command.exists() and b'phase4_infer.py' in command.read_bytes():os.kill(w['pid'],signal.SIGTERM)
   raise TimeoutError('Frozen resource bound reached; partial outputs retained')
  done=[];failed=[]
  for w in workers:
   out=Path(w['out'])/'inference'
   if (out/'completion.json').exists():done.append(w['pid'])
   elif not Path(f"/proc/{w['pid']}/cmdline").exists():failed.append(w['pid'])
  status(stage,completed_pids=done,failed_pids=failed,workers=workers)
  if failed:raise RuntimeError('Worker stopped without completion; raw partial outputs retained')
  if len(done)==len(workers):return
  time.sleep(15)

os.environ.update(PYTHONDONTWRITEBYTECODE='1',HF_HOME=str(Path.home()/'txk/cache/huggingface'),HF_HUB_DISABLE_IMPLICIT_TOKEN='1',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
status('native_token_preflight')
# Each tokenizer is loaded in its previously verified isolated environment; weights not loaded here.
for slug,model in models.items():
 command=[str(model['python']),str(p/'scripts/phase4_native_token_audit.py'),'--model',str(model['directory']),'--slug',slug]
 with (p/'logs'/f'token_audit_{slug}.log').open('wb') as log:result=subprocess.run(command,cwd=p,stdout=log,stderr=subprocess.STDOUT)
 assert result.returncode==0,f'Native input audit failed {slug}; no formal output generated'

smoke=[json.loads(line) for line in (p/'configs/dev20_jobs.jsonl').read_text().splitlines()]
formal=[json.loads(line) for line in (p/'configs/formal700_jobs.jsonl').read_text().splitlines()]
workers=[];resource(list(cfg['smoke_gpus'].values()))
for slug in models:workers.append(inference(slug,smoke,base/slug/'smoke20_v1',cfg['smoke_gpus'][slug]))
dump(p/'reports/exp19_smoke_workers.json',workers);wait(workers,'single_gpu_smokes')
for worker in workers:
 records=[json.loads(line) for line in (Path(worker['out'])/'inference/outputs.jsonl').read_text().splitlines()];jobs={j['job_id']:j for j in smoke};errors=[]
 for r in records:
  try:
   ids=json.loads(r['raw_output'])['ranked_tool_ids'];job=jobs[r['job_id']];valid=not r.get('error') and isinstance(ids,list) and len(ids)==job['output_k'] and len(set(ids))==len(ids) and set(ids)<=set(job['allowed_ids'])
  except Exception:valid=False
  if not valid:errors.append(r['job_id'])
 dump(Path(worker['out'])/'format_gate.json',dict(attempts=len(records),invalid=errors,criterion='Format/resources only, never reference labels'))
 assert len(records)==len(jobs) and not errors,'Protocolsmokefailed;noformalexpansionorrepairretry'

time.sleep(5)
status('launching_formal');workers=[];resource([gpu for group in cfg['formal_gpus'].values() for gpu in group])
for slug in models:
 gpus=cfg['formal_gpus'][slug];partitions=[[] for _ in gpus]
 for job in formal:
  task=json.loads(job['messages'][1]['content'])['original_user_task'];index=int(hashlib.sha256(task.encode()).hexdigest(),16)%len(gpus);partitions[index].append(job)
 for gpu,jobs in zip(gpus,partitions):workers.append(inference(slug,jobs,base/slug/'formal700_v1'/f'gpu{gpu}',gpu))
dump(p/'reports/exp19_formal_workers.json',workers);wait(workers,'formal_running')
for slug in models:
 out=base/slug/'formal700_v1';records={}
 for worker in workers:
  if worker['model']!=slug:continue
  for line in (Path(worker['out'])/'inference/outputs.jsonl').read_text().splitlines():
   r=json.loads(line);assert r['job_id'] not in records;records[r['job_id']]=r
 assert set(records)=={j['job_id'] for j in formal}
 (out/'raw_outputs.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=True)+'\n' for r in records.values()))
 dump(out/'completion.json',dict(status='completed',evaluation_rows=len(formal),unique_payloads=len(records)))
 dump(out/'run_config.json',dict(config=cfg,model=slug,model_manifest_sha256=sha(models[slug]['directory']/'download_manifest.json'),infer_source_sha256=sha(p/'scripts/phase4_infer.py'),pipeline_sha256=sha(__file__),jobs_sha256=sha(p/'configs/formal700_jobs.jsonl')))
archive=p/'reports/exp19_raw_v1.tar.gz';assert not archive.exists()
with tarfile.open(archive,'w:gz') as tar:
 for folder in [base,p/'reports/native_token_audits']:
  for file in folder.rglob('*'):
   assert not file.is_symlink()
   if file.is_file():tar.add(file,arcname=str(file.relative_to(p)),recursive=False)
dump(p/'reports/exp19_archive.json',dict(path=str(archive),bytes=archive.stat().st_size,sha256=sha(archive)));status('completed',models=list(models),evaluation_rows_per_model=len(formal))
