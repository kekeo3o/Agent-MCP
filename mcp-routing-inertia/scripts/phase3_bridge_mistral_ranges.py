"""Local public-download supplement over pinned authorized SSH; credentials never saved."""
import base64
import concurrent.futures
import getpass
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.request
import paramiko

root=Path(__file__).resolve().parents[1];spec=json.loads((root/'configs/phase3_mistral_download.json').read_text());remote=spec['destination']
assert remote=='/home/pcl/txk/models/other-models/mistral7b-v03'
out=root/'.cache/phase3/mistral_bridge';out.mkdir(parents=True,exist_ok=True);block=8*1024*1024
class Pin(paramiko.MissingHostKeyPolicy):
    def missing_host_key(self,client,hostname,key):
        actual=dict(host=hostname,algorithm=key.get_name(),sha256=base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode())
        assert actual==json.loads((root/'reports/phase3/ssh_host_fingerprint.json').read_text()),'SSH host identity changed'
        client.get_host_keys().add(hostname,key.get_name(),key)
client=paramiko.SSHClient();client.set_missing_host_key_policy(Pin());password=getpass.getpass('SSH password (not retained): ')
client.connect('192.168.204.54',username='pcl',password=password,allow_agent=False,look_for_keys=False,timeout=15);del password
client.get_transport().set_keepalive(15)
sftp=paramiko.SFTPClient.from_transport(client.get_transport(),window_size=64*1024*1024,max_packet_size=1024*1024)
jobs=[]
for entry in reversed(spec['files']):
    if not entry['path'].startswith('model-'):continue
    assert re.fullmatch(r'model-[0-9]+-of-[0-9]+\.safetensors',entry['path'])
    directory=remote+'/.ranges/'+entry['path']
    try:existing={x.filename:x.st_size for x in sftp.listdir_attr(directory)}
    except FileNotFoundError:sftp.mkdir(directory);existing={}
    for index in range((entry['bytes']+block-1)//block):
        size=min(block,entry['bytes']-index*block)
        if existing.get(f'{index:05d}.part')!=size:jobs.append((entry,index))
print('Bridge snapshot missing chunks:',len(jobs),'reverse shard order avoids duplicating DGX front-of-queue downloads',flush=True)
def download(entry,index):
    folder=out/entry['path'];folder.mkdir(exist_ok=True);path=folder/f'{index:05d}.part';start=index*block;end=min(entry['bytes'],start+block)-1
    if path.exists() and path.stat().st_size==end-start+1:return path
    for attempt in range(4):
        try:
            request=urllib.request.Request(entry['url'],headers={'Range':f'bytes={start}-{end}'})
            with urllib.request.urlopen(request,timeout=60) as response:
                assert response.status==206 and response.headers.get('Content-Range','').startswith(f'bytes {start}-{end}/')
                data=response.read(end-start+2)
            assert len(data)==end-start+1
            temp=path.with_suffix('.partial');temp.write_bytes(data);temp.replace(path);return path
        except Exception:
            if attempt==3:raise
            time.sleep(1)
completed=0;uploaded_bytes=0;errors=[];pool=concurrent.futures.ThreadPoolExecutor(max_workers=6)
try:
    futures={pool.submit(download,*job):job for job in jobs}
    for future in concurrent.futures.as_completed(futures):
        try:
            try:sftp.stat(remote+'/download_manifest.json');print('DGX final model manifest ready; stopping supplemental transfers',flush=True);break
            except FileNotFoundError:pass
            entry,index=futures[future];path=future.result();target=remote+'/.ranges/'+entry['path']+f'/{index:05d}.part'
            try:present=sftp.stat(target).st_size==path.stat().st_size
            except FileNotFoundError:present=False
            if not present:
                temp=target+'.bridge_partial';sftp.put(str(path),temp);sftp.posix_rename(temp,target);uploaded_bytes+=path.stat().st_size
            completed+=1
        except Exception as exc:errors.append(repr(exc))
        (out/'progress.json').write_text(json.dumps(dict(completed=completed,planned=len(jobs),uploaded_bytes=uploaded_bytes,errors=errors,updated_unix=time.time())))
        if completed%25==0:print('Bridge completed',completed,'uploaded bytes',uploaded_bytes,'errors',len(errors),flush=True)
finally:
    pool.shutdown(wait=True,cancel_futures=True);sftp.close();client.close()
