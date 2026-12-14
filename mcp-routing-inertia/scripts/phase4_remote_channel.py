"""Interactive authenticated channel. Password is entered once, never saved/logged.

JSON lines: {op:exec, command:...}, {op:put,local:...,remote:...},
{op:get,remote:...,local:...}, {op:close}. Remote mutations confined to ~/txk.
"""
import base64
import getpass
import hashlib
import json
from pathlib import Path
import sys
import paramiko

root=Path(__file__).resolve().parents[1]
ssh=paramiko.SSHClient()
class Pin(paramiko.MissingHostKeyPolicy):
    def missing_host_key(self,client,hostname,key):
        path=root/'reports/phase4/ssh_host_fingerprint.json'
        prior=root/'reports/phase3/ssh_host_fingerprint.json'
        data={'host':hostname,'algorithm':key.get_name(),'sha256':base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode()}
        if prior.exists() and json.loads(prior.read_text())!=data: raise RuntimeError('Pinned prior host key changed')
        if path.exists() and json.loads(path.read_text())!=data: raise RuntimeError('Host key changed')
        path.parent.mkdir(parents=True,exist_ok=True)
        if not path.exists():path.write_text(json.dumps(data,indent=2))
        client.get_host_keys().add(hostname,key.get_name(),key)
ssh.set_missing_host_key_policy(Pin())
password=getpass.getpass('SSH password (not retained): ')
ssh.connect('192.168.204.54',username='pcl',password=password,allow_agent=False,look_for_keys=False,timeout=15)
del password
ssh.get_transport().set_keepalive(15)
sftp=ssh.open_sftp(); remote_root=sftp.normalize('.')+'/txk/'
print(json.dumps({'connected':True,'remote_root':remote_root}),flush=True)
for line in sys.stdin:
    try:
        req=json.loads(line); op=req['op']
        if op=='close': break
        if op=='exec':
            _,stdout,stderr=ssh.exec_command(req['command'],timeout=req.get('timeout',60))
            response={'stdout':stdout.read().decode(errors='replace'),'stderr':stderr.read().decode(errors='replace'),'exit_code':stdout.channel.recv_exit_status()}
        else:
            remote=req['remote']
            if not remote.startswith(remote_root) or '..' in Path(remote).parts: raise ValueError('Outside txk')
            local=Path(req['local']).resolve()
            if not local.is_relative_to(root): raise ValueError('Outside local research project')
            if op=='put': sftp.put(str(local),remote)
            elif op=='get': local.parent.mkdir(parents=True,exist_ok=True); sftp.get(remote,str(local))
            else: raise ValueError(op)
            response={'op':op,'bytes':sftp.stat(remote).st_size}
        print(json.dumps(response,ensure_ascii=True),flush=True)
    except Exception as exc:
        print(json.dumps({'error':type(exc).__name__,'message':str(exc)}),flush=True)
sftp.close(); ssh.close()
