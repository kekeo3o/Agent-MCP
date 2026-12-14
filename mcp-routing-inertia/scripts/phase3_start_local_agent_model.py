"""Available Phase II model for an explicitly separate execution pilot.

This is still Qwen3-1.7B Q8, NOT stronger-model validation. Private localhost
service may be forwarded only through the user's authorized DGX SSH connection.
"""
import json
import os
from pathlib import Path
import socket
import subprocess
import time
import urllib.request
root=Path(__file__).resolve().parents[1];old=root/'.cache/phase2';out=root/'.cache/phase3/agent_model';out.mkdir(exist_ok=True)
sock=socket.socket();sock.settimeout(1)
try:sock.connect(('127.0.0.1',18766));raise RuntimeError('Port already in use; refuse unidentified service')
except (ConnectionRefusedError,TimeoutError):pass
finally:sock.close()
env={k:v for k,v in os.environ.items() if k.upper() in ['SYSTEMROOT','WINDIR','PATH','TEMP','TMP','COMSPEC']};env['TEMP']=str(root/'.cache/tmp');env['TMP']=env['TEMP']
env['CUDA_CACHE_PATH']=str(root/'.cache/phase3/cuda_local');Path(env['CUDA_CACHE_PATH']).mkdir(exist_ok=True,parents=True)
args=[str(old/'llama-b6000/llama-server.exe'),'-m','Qwen3-1.7B-Q8_0.gguf','-ngl','99','-c','8192','-np','1','-t','8','-b','512','-ub','128','--host','127.0.0.1','--port','18766','--no-webui','--jinja','--chat-template-kwargs','{"enable_thinking":false}','--reasoning-budget','0','--reasoning-format','none']
log=(out/'server.log').open('a',encoding='utf8');p=subprocess.Popen(args,cwd=old,env=env,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
meta=dict(pid=p.pid,command=args,started_unix=time.time(),model='Qwen3-1.7B Q8_0',weight_sha256='061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a',runtime='llama.cpp b6000 4762ad73',scope='separate single-server Agent pilot; not Exp15 stronger model')
(out/'process.json').write_text(json.dumps(meta,indent=2))
for _ in range(60):
    if p.poll() is not None:raise RuntimeError('Server exited; inspect phase3 log')
    try:
        with urllib.request.urlopen('http://127.0.0.1:18766/health',timeout=1) as r:
            if r.status==200:print('Phase III baseline local Agent model ready, PID',p.pid,flush=True);break
    except Exception:time.sleep(1)
else:raise TimeoutError('Startup pending; process/log preserved')
