"""Distribute independent, never-repeated native-v3 trials across identical V100 replicas."""
import argparse,asyncio,hashlib,importlib.util,json,time,urllib.request
from pathlib import Path
parser=argparse.ArgumentParser();parser.add_argument('--gpu',type=int,required=True);args=parser.parse_args()
p=Path.home()/'txk/projects/mcp-routing-inertia/phase3'
spec=importlib.util.spec_from_file_location('native',p/'scripts/phase3_remote_agent_native_v3.py');native=importlib.util.module_from_spec(spec);spec.loader.exec_module(native)
port=18770+args.gpu
cfg=json.loads((p/'configs/phase3_agent_native_v3_pilot.json').read_text());cfg['executor_model']['endpoint']=f'DGX loopback-only{port}'
out=p/'results/exp17/qwen8b_native_public10_v3'
def post(path,payload):
    data=json.dumps(payload,ensure_ascii=False).encode();req=urllib.request.Request(f'http://127.0.0.1:{port}'+path,data=data,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=180) as response:return json.load(response)
native.post=post
async def main():
    provenance=dict(gpu=args.gpu,port=port,config=cfg,wrapper_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),controller_sha256=hashlib.sha256((p/'scripts/phase3_remote_agent_native_v3.py').read_bytes()).hexdigest(),policy='Identical fixed experimental parameters; producer endpoint/hardware metadata only. Atomic mkdir claims prevent duplicate execution; in-progress folders always skipped, never resumed or retried.')
    (out/f'parallel_worker_gpu{args.gpu}_config.json').write_text(json.dumps(provenance,indent=2))
    tasks=sorted((Path.home()/'txk/datasets/external-benchmarks/mcpmark/tasks_public').glob('*/*/description.md'))
    planned=[(t.parent,c) for t in tasks for c in cfg['conditions']]
    planned=[(t,c) for t,c in planned if int(native.sha([t.parent.name,t.name,c])[:8],16)%4+1==args.gpu]
    for task,condition in planned:
        trialid=native.sha([task.parent.name,task.name,condition,cfg['seed']])[:16];folder=out/'trials'/trialid
        if folder.exists():native.append(out/f'parallel_worker_gpu{args.gpu}.jsonl',dict(trial_id=trialid,status='existing_claim_skipped_without_retry'));continue
        try:
            record=await native.trial(task,condition,out,cfg);native.append(out/f'parallel_worker_gpu{args.gpu}.jsonl',dict(status='completed',result=record));print(json.dumps(record),flush=True)
        except Exception as exc:
            native.append(out/f'parallel_worker_gpu{args.gpu}.jsonl',dict(trial_id=trialid,status='claim_collision_or_execution_error_preserved',error=repr(exc)))
    (out/f'parallel_worker_gpu{args.gpu}_completed.json').write_text(json.dumps(dict(status='completed',time=time.time())))
asyncio.run(main())
