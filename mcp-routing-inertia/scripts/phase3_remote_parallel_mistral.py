"""Launch fixed task-hashed inference replicas on explicitly authorized GPUs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('--jobs', required=True)
parser.add_argument('--name', required=True)
parser.add_argument('--gpus', type=int, nargs='+', required=True)
parser.add_argument('--experiment', choices=['exp15','exp16'], default='exp15')
parser.add_argument('--model-slug', default='mistral7b_v03')
parser.add_argument('--model-directory', default='/home/pcl/txk/models/other-models/mistral7b-v03')
parser.add_argument('--config', default='/home/pcl/txk/projects/mcp-routing-inertia/phase3/configs/mistral7b.json')
args = parser.parse_args()
root = Path.home()/'txk'
project = root/'projects/mcp-routing-inertia'
phase = project/'phase3'
assert len(set(args.gpus)) == len(args.gpus) and set(args.gpus) <= set(range(8))
model_root=(phase/'results'/args.experiment/args.model_slug).resolve()
assert model_root.is_relative_to(phase/'results'/args.experiment)
run = (model_root/args.name).resolve()
assert run.is_relative_to(model_root) and not run.exists()
model_directory=Path(args.model_directory).resolve();assert model_directory.is_relative_to(root/'models')
jobs_path = Path(args.jobs).resolve()
assert jobs_path.is_relative_to(phase)
jobs = [json.loads(line) for line in jobs_path.read_text().splitlines() if line]
by = [[] for _ in args.gpus]
for job in jobs:
    message = next(m for m in job['messages'] if m['role'] == 'user')
    task = json.loads(message['content'])['original_user_task']
    index = int(hashlib.sha256(task.encode()).hexdigest(), 16) % len(by)
    by[index].append(job)
status = subprocess.run(['nvidia-smi', '--query-gpu=index,memory.used,utilization.gpu', '--format=csv,noheader,nounits'], capture_output=True, text=True, check=True)
for line in status.stdout.splitlines():
    index, memory, utilization = map(int, line.split(','))
    if index in args.gpus:
        assert memory < 512 and utilization < 10, f'GPU {index} occupied; no worker launched'
run.mkdir(parents=True)
workers = []
base_cfg = json.loads(Path(args.config).read_text())
for index, gpu in enumerate(args.gpus):
    worker = run/f'gpu{gpu}'
    worker.mkdir()
    jobs_file = worker/'jobs.jsonl'
    jobs_file.write_text(''.join(json.dumps(x, ensure_ascii=True)+'\n' for x in by[index]))
    cfg = dict(base_cfg, physical_gpu=gpu)
    config_file = worker/'config.json'
    config_file.write_text(json.dumps(cfg, indent=2))
    command = [str(project/'environments/phase3-mistral/bin/python'), str(phase/'scripts/infer.py'),
               '--model', str(model_directory), '--jobs', str(jobs_file),
               '--out', str(worker/'inference'), '--config', str(config_file)]
    with (worker/'execution.log').open('wb') as log:
        process = subprocess.Popen(command, env=dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu)),
                                   stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   start_new_session=True)
    workers.append(dict(gpu=gpu, pid=process.pid, planned_evaluation_rows=len(by[index])))
    (run/'workers.json').write_text(json.dumps(workers, indent=2))
(run/'run_config.json').write_text(json.dumps(dict(jobs_sha256=hashlib.sha256(jobs_path.read_bytes()).hexdigest(),
    launcher_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), workers=workers,
    task_partition='sha256(original_user_task) modulo replica count; no reference labels',
    model_manifest_sha256=hashlib.sha256((model_directory/'download_manifest.json').read_bytes()).hexdigest()), indent=2))
print(json.dumps(workers))
