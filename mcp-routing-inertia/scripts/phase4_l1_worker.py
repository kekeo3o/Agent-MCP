"""One-step native prediction. No MCP execution or live backend claims."""
import argparse,json,time,urllib.request,hashlib,os
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--jobs',required=True);p.add_argument('--out',required=True);p.add_argument('--port',type=int,required=True);a=p.parse_args();out=Path(a.out);assert not out.exists();out.mkdir(parents=True)
jobs=[json.loads(s) for s in Path(a.jobs).read_text().splitlines()];(out/'run_config.json').write_text(json.dumps(dict(jobs_sha256=hashlib.file_digest(Path(a.jobs).open('rb'),'sha256').hexdigest(),source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),port=a.port,scope='L1 offline unqualified8B next action; no MCP execution',attempts=len(jobs)),indent=2))
for i,j in enumerate(jobs):
 t=time.time();record=dict(job_id=j['job_id'],payload=j['payload'],index=i)
 try:
  req=urllib.request.Request(f'http://127.0.0.1:{a.port}/v1/chat/completions',data=json.dumps(j['payload']).encode(),headers={'Content-Type':'application/json'})
  with urllib.request.urlopen(req,timeout=330) as r:record['raw_response']=json.load(r)
 except Exception as e:record['error']=repr(e)
 record['latency_seconds']=time.time()-t
 with (out/'raw_outputs.jsonl').open('a') as f:f.write(json.dumps(record,ensure_ascii=True)+'\n');f.flush();os.fsync(f.fileno())
 (out/'progress.json').write_text(json.dumps(dict(completed=i+1,planned=len(jobs))))
(out/'completion.json').write_text(json.dumps(dict(status='completed',attempts=len(jobs))))
