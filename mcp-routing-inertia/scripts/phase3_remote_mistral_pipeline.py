"""Finish transport, native smoke, then the frozen main panel; no labels on DGX."""
import json
import os
from pathlib import Path
import subprocess
import time

root=Path.home()/'txk';phase=root/'projects/mcp-routing-inertia/phase3';model=root/'models/other-models/mistral7b-v03'
python=root/'projects/mcp-routing-inertia/environments/phase3-mistral/bin/python'
report=phase/'reports/mistral_pipeline_status.json'
def status(stage,**extra):report.write_text(json.dumps(dict(stage=stage,pid=os.getpid(),updated_unix=time.time(),**extra),indent=2))
def run(command,log,env=None):
    with (phase/'logs'/log).open('wb') as output:
        result=subprocess.run([str(x) for x in command],env=env,stdout=output,stderr=subprocess.STDOUT)
    if result.returncode:status('failed',log=log,returncode=result.returncode);raise RuntimeError(log)

status('waiting_existing_public_transport')
existing=Path('/proc/3386649/cmdline')
while existing.exists() and b'public_model_download.py' in existing.read_bytes():time.sleep(15)
for attempt in range(4):
    if (model/'download_manifest.json').exists():break
    status('resuming_pinned_transport',attempt=attempt+2)
    with (phase/'logs'/f'mistral_download_resume_{attempt+2}.log').open('wb') as output:
        subprocess.run([str(python),str(phase/'scripts/public_model_download.py'),'--spec',str(phase/'configs/mistral_download.json')],stdout=output,stderr=subprocess.STDOUT)
assert (model/'download_manifest.json').exists(),'Public transport incomplete after bounded resumptions'
status('native_tokenizer_audit');run([python,phase/'scripts/mistral_tokenizer_audit.py'],'mistral_tokenizer_pipeline.log')
gpu=subprocess.run(['nvidia-smi','--query-gpu=index,memory.used,utilization.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True)
index,memory,utilization=next(map(int,line.split(',')) for line in gpu.stdout.splitlines() if int(line.split(',')[0])==6)
assert memory<512 and utilization<10,'AuthorizedGPU6currentlyoccupied; no other process stopped'
status('single_gpu_protocol_smoke',gpu=6)
smoke=phase/'results/exp15/mistral7b_v03/protocol_smoke20_v1'
run([python,phase/'scripts/infer.py','--model',model,'--jobs',phase/'configs/protocol_smoke20_batched_v2.jsonl','--out',smoke,'--config',phase/'configs/mistral7b.json'],
    'mistral_protocol_smoke20_v1.log',env=dict(os.environ,CUDA_VISIBLE_DEVICES='6'))
jobs={r['job_id']:r for r in map(json.loads,(phase/'configs/protocol_smoke20_batched_v2.jsonl').read_text().splitlines())}
records=[json.loads(line) for line in (smoke/'outputs.jsonl').read_text().splitlines()];errors=[];grammar_count=0
for record in records:
    job=jobs[record['job_id']]
    if not job['grammar']:continue
    grammar_count+=1
    try:
        value=json.loads(record['raw_output'])['ranked_tool_ids'];valid=isinstance(value,list) and all(isinstance(x,str) for x in value) and len(value)==job['output_k'] and len(set(value))==len(value) and set(value)<=set(job['allowed_ids']) and not record.get('error')
    except (ValueError,KeyError,TypeError):valid=False
    if not valid:errors.append(record['job_id'])
(smoke/'grammar_gate.json').write_text(json.dumps(dict(grammar_outputs=grammar_count,invalid=errors,criterion='Infrastructure/format only; no reference-tool labels'),indent=2))
assert not errors and grammar_count>0,'Native grammar smoke failed; no main run or repair retry'
status('launching_frozen_main',gpus=[1,2,3,4])
run([python,phase/'scripts/parallel_mistral.py','--jobs',phase/'configs/formal500_top10.jsonl','--name','formal500_4gpu_v1','--gpus','1','2','3','4'], 'mistral_formal_launch_v1.log')
formal=phase/'results/exp15/mistral7b_v03/formal500_4gpu_v1'
workers=json.loads((formal/'workers.json').read_text())
while True:
    done=[]
    for worker in workers:
        folder=formal/f"gpu{worker['gpu']}"/'inference'
        if (folder/'completion.json').exists():done.append(worker['gpu']);continue
        proc=Path(f"/proc/{worker['pid']}/cmdline")
        assert proc.exists() and b'infer.py' in proc.read_bytes(),f"Worker{worker['pid']}endedwithoutcompletion;partialoutputpreserved"
    status('main_running',completed_gpus=done,gpus=[1,2,3,4])
    if len(done)==len(workers):break
    time.sleep(15)
run([python,phase/'scripts/collect_mistral.py','--name','formal500_4gpu_v1'],'mistral_collect_formal.log')
status('completed',model='mistralai/Mistral-7B-Instruct-v0.3',panels=['common300_v1','extension200_v1'],note='Actualoutputscomplete;referenceevaluationremainslocal')
