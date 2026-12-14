"""Old ten public tasks are regression diagnostics only, never new evidence."""
import json,os,subprocess,shutil,time,hashlib,tarfile
from pathlib import Path
B=Path.home()/'txk';BASE=B/'projects/mcp-routing-inertia';P=BASE/'phase4';PY=BASE/'environments/mcp-smoke/bin/python';HF=BASE/'environments/phase3/bin/python';public=P/'public_executor_regression';assert not public.exists();public.mkdir();assets=public/'assets';assets.mkdir();source=B/'datasets/external-benchmarks/mcpmark'
tasks=sorted((source/'tasks_public').glob('*/*/description.md'));assert len(tasks)==10
for f in tasks:
 d=public/'tasks'/f.parent.parent.name/f.parent.name;d.mkdir(parents=True)
 for name in ['description.md','verify.py','meta.json']:shutil.copyfile(f.parent/name,d/name)
 archive=assets/(f.parent.parent.name+'.zip')
 if not archive.exists():shutil.copyfile(source/archive.name,archive)
services=[];workers=[]
for gpu,port in [(2,18780),(4,18781)]:
 assert int(subprocess.check_output(['nvidia-smi','--id='+str(gpu),'--query-gpu=memory.used','--format=csv,noheader,nounits'],text=True).strip())<100
 log=(P/'logs'/f'regression_service_gpu{gpu}_v1.log').open('w');q=subprocess.Popen([str(HF),str(P/'scripts/phase4_regression_executor_server.py'),'--gpu',str(gpu),'--port',str(port)],env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(gpu),PYTHONDONTWRITEBYTECODE='1'),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT);services.append(dict(gpu=gpu,port=port,pid=q.pid))
(P/'reports/regression_services.json').write_text(json.dumps(services,indent=2));deadline=time.time()+300
while not all((P/f'results/exp21_executor_services/regnative8b_gpu{s["gpu"]}_v1/ready.json').exists() for s in services):
 if time.time()>deadline:raise TimeoutError('Regression service startup')
 time.sleep(3)
for index,s in enumerate(services):
 cfg=dict(seed=0,k=5,max_turns=45,max_calls=30,max_reretrievals=3,max_trial_seconds=600,max_output_tokens=4096,context_length=16384,observation_chars=None,conditions=['all_tools'],endpoint=f'http://127.0.0.1:{s["port"]}',executor_model=dict(model='Qwen/Qwen3-8B',dtype='float16'),task_names=[f.parent.parent.name+'/'+f.parent.name for f in tasks[index::2]],scope='Original10task regression ONLY; not development or holdout')
 name=f'qwen8b_regression_worker{index}_v1';config=P/'configs'/(name+'.json');config.write_text(json.dumps(cfg,indent=2));log=(P/'logs'/(name+'.log')).open('w');q=subprocess.Popen([str(PY),str(P/'scripts/phase4_regression_agent.py'),'--name',name,'--config',str(config)],stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'));workers.append(q)
while any(w.poll() is None for w in workers):time.sleep(5)
assert all(w.returncode==0 for w in workers)
for s in services:
 try:os.kill(s['pid'],15)
 except ProcessLookupError:pass
(P/'reports/regression_completion.json').write_text(json.dumps(dict(status='completed',original_tasks=10,scope='regression only'),indent=2))
