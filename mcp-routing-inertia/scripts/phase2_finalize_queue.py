"""Analyze saved results only after the inference followup queue has actually ended."""
import sys,time,subprocess,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]; log=root/'logs/phase2/control_recovery.log'; py=root/'.venv/Scripts/python.exe'
def log_finished():
    if not log.exists(): return False
    data=log.read_bytes()
    # PowerShell 5 redirects text as UTF16. Support both without interpreting data as code.
    text=data.decode('utf-16',errors='replace') if data.startswith((b'\xff\xfe',b'\xfe\xff')) else data.decode('utf-8',errors='replace')
    return 'Control recovery queue finished' in text
while not log_finished(): time.sleep(15)
commands=[['-m','routing_inertia.phase2.control_analysis'],['run_phase2.py','reports','--config','configs/phase2_full.json'],['-m','routing_inertia.phase2.validation']]
status=[]
for command in commands:
    r=subprocess.run([str(py),*command],cwd=root)
    status.append(dict(command=command,returncode=r.returncode)); print('Finalization command completed',command,r.returncode,flush=True)
(root/'reports/phase2/finalization_queue_status.json').write_text(json.dumps(status,indent=2),encoding='utf-8')
print('Finalization queue finished',flush=True)
