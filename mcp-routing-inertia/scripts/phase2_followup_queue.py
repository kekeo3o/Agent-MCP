"""Wait for the already-running frozen formal experiment, then execute fixed followups."""
import sys,time,subprocess,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]; py=root/'.venv/Scripts/python.exe'; formal=root/'results/phase2/exp10/formal_v1'
while not (formal/'factorial_effects.csv').exists(): time.sleep(15)
metrics=json.loads((formal/'metrics.json').read_text(encoding='utf-8'))
if metrics['attempts']!=4800 or metrics['status']!='completed': raise RuntimeError('Unexpected formal completion state; do not silently run dependent experiments')
commands=[['-m','routing_inertia.phase2.followups','--config','configs/phase2_controls.json','--mode','repetition','--name','repetition_v1'],['-m','routing_inertia.phase2.followups','--config','configs/phase2_controls.json','--mode','identity','--name','identity_v1'],['-m','routing_inertia.phase2.llm_sensitivity'],['-m','routing_inertia.phase2.state']]
for cmd in commands:
    completed=subprocess.run([str(py),*cmd],cwd=root)
    if completed.returncode: print('Noncritical followup failed:',cmd,completed.returncode,flush=True)
print('Followup queue finished',flush=True)
