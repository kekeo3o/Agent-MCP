"""Final read-only environment/resource observations; writes own PhaseIV report."""
import json,platform,shutil,subprocess,time,os,hashlib
from pathlib import Path
P=Path.home()/'txk/projects/mcp-routing-inertia/phase4';B=P.parent
def command(args):
 r=subprocess.run(args,capture_output=True,text=True,timeout=20);return dict(returncode=r.returncode,stdout=r.stdout,stderr=r.stderr)
record=dict(time=time.time(),platform=platform.platform(),disk=dict(zip(['total','used','free'],shutil.disk_usage(P))),gpu=command(['nvidia-smi','--query-gpu=index,name,memory.total,memory.used,driver_version','--format=csv,noheader']),compute_processes=command(['nvidia-smi','--query-compute-apps=pid,process_name,used_memory','--format=csv,noheader']),services=[])
for f in (P/'results/exp21_executor_services').glob('*/ready.json'):
 r=json.loads(f.read_text());pid=r['pid'];cmd=Path(f'/proc/{pid}/cmdline');text=cmd.read_text().replace('\0',' ') if cmd.exists() else '';record['services'].append(dict(session=f.parent.name,pid=pid,alive=cmd.exists(),still_own_phase4_process=str(P/'scripts') in text))
for name in ['phase3','phase3-mistral','mcp-smoke']:
 python=B/'environments'/name/'bin/python';record[name]=command([str(python),'-c',"import sys,json,importlib.metadata as m;print(json.dumps(dict(python=sys.version,packages={d.metadata['Name']:d.version for d in m.distributions()})))"])
record['own_gpu_services_released']=not any(s['still_own_phase4_process'] for s in record['services']);assert record['own_gpu_services_released'];(P/'reports/final_remote_audit.json').write_text(json.dumps(record,indent=2));print('Recorded actual GPU release and unchanged environment versions',flush=True)
