"""Explicit new run after a null-description preprocessing error; never overwrite partials."""
import sys,time,subprocess,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]; py=root/'.venv/Scripts/python.exe'; log=root/'logs/phase2/followup_queue_configured.log'
while True:
    data=log.read_bytes() if log.exists() else b''; text=data.decode('utf-16',errors='replace') if data.startswith((b'\xff\xfe',b'\xfe\xff')) else data.decode('utf-8',errors='replace')
    if 'Followup queue finished' in text: break
    time.sleep(15)
status=[]
for mode in ['repetition','identity']:
    old=root/'results/phase2/exp10'/f'{mode}_v1'
    if (old/'metrics.json').exists(): continue
    rows=sum(1 for _ in (old/'rows.jsonl').open(encoding='utf-8')) if (old/'rows.jsonl').exists() else 0
    (old/'failure.json').write_text(json.dumps(dict(stage='candidate-control preprocessing',error='TypeError in tokenize(None) from optional real schema description',partial_rows=rows,policy='Preserved partial first outputs; explicit corrected v2 uses identical cached payloads when available. No repair/retry of invalid model outputs.'),indent=2),encoding='utf-8')
    cmd=[str(py),'-m','routing_inertia.phase2.followups','--config','configs/phase2_controls.json','--mode',mode,'--name',f'{mode}_v2']; r=subprocess.run(cmd,cwd=root); status.append(dict(mode=mode,run=f'{mode}_v2',returncode=r.returncode))
(root/'reports/phase2/control_recovery_status.json').write_text(json.dumps(status,indent=2),encoding='utf-8'); print('Control recovery queue finished',flush=True)
