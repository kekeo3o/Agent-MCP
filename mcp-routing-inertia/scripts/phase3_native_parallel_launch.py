"""Launch hardware replicas only after frozen Mistral job has completed and released GPUs."""
import json,os,subprocess,time
from pathlib import Path
p=Path.home()/'txk/projects/mcp-routing-inertia/phase3';python=Path.home()/'txk/projects/mcp-routing-inertia/environments/phase3/bin/python';mcp=python.parents[2]/'mcp-smoke/bin/python'
while json.loads((p/'reports/mistral_pipeline_status.json').read_text())['stage']!='completed':time.sleep(15)
source=(p/'scripts/phase3_remote_native_executor_server.py').read_text();source=source.replace("out=phase/'results/exp17/qwen8b_native_executor_v3'","out=phase/f'results/exp17/qwen8b_native_executor_v3_gpu{args.gpu}'")
assert "out=phase/f'results/exp17/qwen8b_native_executor_v3_gpu{args.gpu}'" in source
replica=p/'scripts/native_executor_v3_replica.py';assert not replica.exists();replica.write_text(source)
resources=subprocess.run(['nvidia-smi','--query-gpu=index,memory.used,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True)
states={int(row.split(',')[0]):list(map(int,row.split(',')[1:])) for row in resources.stdout.splitlines()}
records=[]
for gpu in [1,2,3,4]:
    assert states[gpu][0]<512 and states[gpu][1]<10,'Authorized GPU occupied, refuse stop/replacement'
    log=(p/f'logs/native_executor_v3_gpu{gpu}.log').open('wb');proc=subprocess.Popen([str(python),str(replica),'--gpu',str(gpu),'--port',str(18770+gpu)],cwd=p,env=dict(os.environ,CUDA_VISIBLE_DEVICES=str(gpu)),stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True);records.append(dict(gpu=gpu,server_pid=proc.pid,port=18770+gpu))
(p/'reports/native_parallel_launch.json').write_text(json.dumps(records,indent=2))
for record in records:
    ready=p/f"results/exp17/qwen8b_native_executor_v3_gpu{record['gpu']}/ready.json"
    while not ready.exists():
        assert Path(f"/proc/{record['server_pid']}").exists(),'Replica failed to load';time.sleep(5)
    log=(p/f"logs/native_agent_v3_gpu{record['gpu']}.log").open('wb');worker=subprocess.Popen([str(mcp),str(p/'scripts/phase3_native_parallel_worker.py'),'--gpu',str(record['gpu'])],cwd=p,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True);record['worker_pid']=worker.pid
(p/'reports/native_parallel_launch.json').write_text(json.dumps(records,indent=2))
