import argparse,hashlib,json,platform,sys
from pathlib import Path
from transformers import AutoTokenizer
parser=argparse.ArgumentParser();parser.add_argument('--model');parser.add_argument('--slug');args=parser.parse_args();p=Path.home()/'txk/projects/mcp-routing-inertia/phase4';out=p/'reports/native_token_audits';out.mkdir(exist_ok=True);tok=AutoTokenizer.from_pretrained(args.model,local_files_only=True,trust_remote_code=False);kwargs={'enable_thinking':False} if 'qwen' in args.slug else {};results=[]
for name in ['dev20','formal700']:
 jobs={j['job_id']:j for j in map(json.loads,(p/'configs'/f'{name}_jobs.jsonl').read_text().splitlines())};overflow=[]
 with (out/f'{args.slug}_{name}.jsonl').open('w') as stream:
  for job in jobs.values():
   assert set(job)=={'job_id','messages','allowed_ids','output_k','grammar','max_new_tokens'}
   data=json.loads(job['messages'][1]['content']);assert set(job['allowed_ids'])=={x['id'] for x in data['candidate_tools']};assert set(data)=={'original_user_task','completed_history_data','candidate_tools'}
   rendered=tok.apply_chat_template(job['messages'],tokenize=False,add_generation_prompt=True,**kwargs);n=len(tok.encode(rendered,add_special_tokens=False));row=dict(job_id=job['job_id'],input_tokens=n,input_characters=len(rendered),overflow=n+job['max_new_tokens']>8192);stream.write(json.dumps(row)+'\n')
   if row['overflow']:overflow.append(row)
 results.append(dict(panel=name,unique_payloads=len(jobs),overflows=overflow))
(out/f'{args.slug}_summary.json').write_text(json.dumps(dict(python=sys.version,platform=platform.platform(),model=args.model,panels=results),indent=2));assert not any(r['overflows'] for r in results)
print('Native tokenizer all inputs fit; no truncation or labels in job envelopes')
