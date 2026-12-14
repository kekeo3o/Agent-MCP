"""Shared native input exclusion before ALL L1 menu groups, then actual generation."""
import json,subprocess,os,time,hashlib,tarfile
from pathlib import Path
from transformers import AutoTokenizer
BASE=Path.home()/'txk/projects/mcp-routing-inertia';P=BASE/'phase4';HF=BASE/'environments/phase3/bin/python';out=P/'results/exp20_l1/native8b_v1';assert not out.exists();out.mkdir(parents=True)
jobs=[json.loads(s) for s in (P/'configs/exp20_l1_jobs.jsonl').read_text().splitlines()];groups=json.loads((P/'configs/exp20_l1_state_jobs.json').read_text());tok=AutoTokenizer.from_pretrained(Path.home()/'txk/models/qwen/qwen3-8b',local_files_only=True,trust_remote_code=False);lengths={}
for j in jobs:
 payload=j['payload'];s=tok.apply_chat_template(payload['messages'],tools=payload['tools'],tokenize=False,add_generation_prompt=True,enable_thinking=False);lengths[j['job_id']]=len(tok.encode(s,add_special_tokens=False))
excluded=[state for state,ids in groups.items() if any(lengths[i]+2048>16384 for i in ids)];eligible={i for state,ids in groups.items() if state not in excluded for i in ids};jobs=[j for j in jobs if j['job_id'] in eligible]
(out/'input_audit.json').write_text(json.dumps(dict(lengths=lengths,excluded_state_ids=excluded,planned_states=len(groups),eligible_states=len(groups)-len(excluded),criterion='Any group prompt+2048>16384 excludes all five groups before inference',max_prompt=max(lengths.values())),indent=2));services=[];workers=[]
for gpu,port in [(0,18778),(1,18779)]:
 assert int(subprocess.check_output(['nvidia-smi','--id='+str(gpu),'--query-gpu=memory.used','--format=csv,noheader,nounits'],text=True).strip())<100
 log=(P/'logs'/f'l1_service_gpu{gpu}_v1.log').open('w');q=subprocess.Popen([str(HF),str(P/'scripts/phase4_l1_executor_server.py'),'--gpu',str(gpu),'--port',str(port)],env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(gpu),PYTHONDONTWRITEBYTECODE='1'),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT);services.append(dict(gpu=gpu,port=port,pid=q.pid))
(out/'services.json').write_text(json.dumps(services,indent=2));deadline=time.time()+300
while not all((P/f'results/exp21_executor_services/l1native8b_gpu{x["gpu"]}_v1/ready.json').exists() for x in services):
 if time.time()>deadline:raise TimeoutError('L1 service startup')
 time.sleep(3)
for index,s in enumerate(services):
 partition=[j for j in jobs if int(j['job_id'],16)%2==index];file=out/f'worker{index}_jobs.jsonl';file.write_text(''.join(json.dumps(j,ensure_ascii=True)+'\n' for j in partition));log=(P/'logs'/f'l1_worker{index}_v1.log').open('w');q=subprocess.Popen([str(HF),str(P/'scripts/phase4_l1_worker.py'),'--jobs',str(file),'--out',str(out/f'worker{index}'),'--port',str(s['port'])],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT);workers.append(q)
while any(w.poll() is None for w in workers):time.sleep(5)
assert all(w.returncode==0 for w in workers)
for s in services:
 try:os.kill(s['pid'],15)
 except ProcessLookupError:pass
(out/'completion.json').write_text(json.dumps(dict(status='completed',attempts=len(jobs),states=len(groups)-len(excluded))))
archive=P/'reports/exp20_l1_native8b_v1.tar.gz'
with tarfile.open(archive,'w:gz') as tar:
 for folder in [out]+[P/f'results/exp21_executor_services/l1native8b_gpu{s["gpu"]}_v1' for s in services]:
  for f in folder.rglob('*'):
   if f.is_file():tar.add(f,arcname=str(f.relative_to(P)),recursive=False)
(P/'reports/exp20_l1_archive.json').write_text(json.dumps(dict(bytes=archive.stat().st_size,sha256=hashlib.file_digest(archive.open('rb'),'sha256').hexdigest()),indent=2))
