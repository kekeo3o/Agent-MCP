"""Development-only frozen staged budget experiment; never tunes on holdout."""
import json,os,subprocess,time,tarfile,hashlib
from pathlib import Path
BASE=Path.home()/'txk/projects/mcp-routing-inertia';P=BASE/'phase4';S=P/'scripts';PY=BASE/'environments/mcp-smoke/bin/python';HF=BASE/'environments/phase3/bin/python'
def dump(p,obj):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,indent=2))
def main():
 manifest=json.loads((P/'public_executor/manifest.json').read_text());frozen=json.loads((P/'configs/phase4_frozen_v1.json').read_text());status=P/'reports/exp21_stopfeedback_status.json';assert not status.exists()
 engineering=P/'results/exp21_engineering/relative_native_v1/metrics.json'
 if engineering.exists():
  checked=json.loads(engineering.read_text());assert checked['status']=='passed' and checked['source_sha256']==hashlib.sha256((S/'phase4_executor_engineering.py').read_bytes()).hexdigest()
 else:subprocess.run([str(PY),str(S/'phase4_executor_engineering.py')],check=True)
 services=[]
 for gpu,port in [(3,18774),(7,18775)]:
  check=subprocess.check_output(['nvidia-smi','--id='+str(gpu),'--query-gpu=memory.used','--format=csv,noheader,nounits'],text=True);assert int(check.strip())<100,'GPU occupied; no interference'
  log=(P/'logs'/f'executor_stopfeedback_service_gpu{gpu}_v1.log').open('w');proc=subprocess.Popen([str(HF),str(S/'phase4_native_executor_stopfeedback_server.py'),'--gpu',str(gpu),'--port',str(port)],env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(gpu),PYTHONDONTWRITEBYTECODE='1'),stdout=log,stderr=subprocess.STDOUT);services.append(dict(gpu=gpu,port=port,pid=proc.pid))
 dump(P/'reports/exp21_stopfeedback_services.json',services)
 deadline=time.time()+300
 while not all((P/f'results/exp21_executor_services/native8b_stopfeedback_gpu{x["gpu"]}_v1/ready.json').exists() for x in services):
  if time.time()>deadline:raise TimeoutError('Executor service startup')
  time.sleep(3)
 results=[]
 for index,stage in enumerate(frozen['executor_stagewise_conditions'][-1:]):
  workers=[]
  for worker,service in enumerate(services):
   cfg=dict(seed=0,k=5,max_turns=45,max_calls=30,max_reretrievals=3,max_trial_seconds=600,max_final_feedback=2,conditions=['all_tools'],endpoint='http://127.0.0.1:'+str(service['port']),executor_model=dict(model='Qwen/Qwen3-8B',dtype='float16',native_tools=True),task_names=[x['task_id'] for x in manifest['development'][worker::2]],**stage)
   name=f'qwen8b_dev_stopfeedback_stage{index}_worker{worker}_v1';config=P/'configs'/(name+'.json');dump(config,cfg);log=(P/'logs'/(name+'.log')).open('w');proc=subprocess.Popen([str(PY),str(S/'phase4_native_agent_stopfeedback.py'),'--name',name,'--config',str(config)],stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf8'));workers.append((proc,name))
  dump(status,dict(stage='development_running',budget_stage=index,workers=[dict(pid=p.pid,name=n) for p,n in workers],services=services))
  while any(p.poll() is None for p,n in workers):time.sleep(5)
  for proc,name in workers:
   assert proc.returncode==0,(name,proc.returncode)
   records=json.loads((P/'results/exp21_baseline'/name/'per_sample_results.json').read_text());results.extend(dict(budget_stage=index,**r) for r in records)
 dump(P/'results/exp21_baseline/development_stopfeedback_v1.json',results)
 counts={i:sum(r['official_task_success'] for r in results if r['budget_stage']==i) for i in range(1)}
 # Fixed tie rule: prefer later, less constrained predeclared condition. No holdout accessed.
 selected=max(counts,key=lambda i:(counts[i],i));passed=counts[selected]>=6
 dump(status,dict(stage='development_completed',success_counts=counts,n_tasks_per_stage=10,selected_stage=selected,gate_passed=passed,next='freeze_selected_then_holdout' if passed else '8B_gate_failed_consider_preselected14B',services=services))
 for service in services:
  try:os.kill(service['pid'],15)
  except ProcessLookupError:pass
if __name__=='__main__':main()
