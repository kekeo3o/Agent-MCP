"""Loopback-only native Transformers executor; no paid API or external service."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time
from http.server import BaseHTTPRequestHandler,HTTPServer

parser=argparse.ArgumentParser();parser.add_argument('--gpus',default='3,7');parser.add_argument('--port',type=int,default=18776);args=parser.parse_args()
root=Path.home()/'txk';phase=root/'projects/mcp-routing-inertia/phase4';out=phase/'results/exp21_executor_services'/('native14b_gpus'+args.gpus.replace(',','_')+'_v1')
assert args.gpus in ['3,7','0,1'] and os.environ.get('CUDA_VISIBLE_DEVICES')==args.gpus
for key,value in dict(HF_HOME='cache/huggingface',TORCH_HOME='cache/torch',XDG_CACHE_HOME='cache/xdg',TMPDIR='tmp',CUDA_CACHE_PATH='cache/cuda',TRITON_CACHE_DIR='cache/triton').items():
    path=root/value;path.mkdir(parents=True,exist_ok=True);os.environ[key]=str(path)
os.environ.update(HF_HUB_DISABLE_IMPLICIT_TOKEN='1',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
import torch
import transformers
from transformers import AutoTokenizer,AutoModelForCausalLM

assert not out.exists(),'Immutable server session directory exists';out.mkdir(parents=True)
model_path=root/'models/qwen/qwen3-14b-phase4';torch.set_num_threads(8);torch.manual_seed(0)
tokenizer=AutoTokenizer.from_pretrained(model_path,local_files_only=True,trust_remote_code=False)
model=AutoModelForCausalLM.from_pretrained(model_path,local_files_only=True,trust_remote_code=False,use_safetensors=True,
    torch_dtype=torch.float16,attn_implementation='sdpa',device_map='balanced',max_memory={0:'24GiB',1:'24GiB'}).eval()
model.generation_config.do_sample=False;model.generation_config.temperature=None;model.generation_config.top_p=None;model.generation_config.top_k=None
identity=dict(model='Qwen/Qwen3-14B',dtype='float16',torch=torch.__version__,transformers=transformers.__version__,physical_gpus=args.gpus,
    context_length=16384,host='127.0.0.1',port=args.port,model_manifest_sha256=hashlib.sha256((model_path/'download_manifest.json').read_bytes()).hexdigest(),
    max_generation_seconds=300,device_map={str(k):str(v) for k,v in model.hf_device_map.items()},script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),output_protocol='Native Qwen tools chat template; tool-call tags parsed strictly by the controller; raw generation preserved')
(out/'run_config.json').write_text(json.dumps(identity,indent=2))
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*unused):pass
    def do_POST(self):
        started=time.perf_counter();payload={};status=200
        try:
            size=int(self.headers.get('Content-Length',0));assert 0<size<8*1024*1024
            payload=json.loads(self.rfile.read(size))
            if self.path=='/tokenize':
                content=tokenizer.apply_chat_template(payload['messages'],tools=payload.get('tools'),tokenize=False,add_generation_prompt=True,enable_thinking=False) if 'messages' in payload else payload['content']; result=dict(tokens=tokenizer.encode(content,add_special_tokens=payload.get('add_special',False)))
            elif self.path=='/v1/chat/completions':
                assert payload.get('temperature',0)==0,'Only predeclared deterministic inference supported'
                prompt=tokenizer.apply_chat_template(payload['messages'],tokenize=False,add_generation_prompt=True,enable_thinking=False,tools=payload.get('tools'))
                tokens=tokenizer(prompt,return_tensors='pt',add_special_tokens=False).to('cuda:0')
                n=tokens['input_ids'].shape[1];maximum=int(payload.get('max_tokens',1024));assert n+maximum<=16384,'Native tokenizer context overflow'
                torch.manual_seed(int(payload.get('seed',0)))
                with torch.inference_mode():generated=model.generate(**tokens,max_new_tokens=maximum,max_time=300,do_sample=False,pad_token_id=tokenizer.eos_token_id)
                output=generated[0,n:];text=tokenizer.decode(output,skip_special_tokens=True)
                result=dict(model=identity['model'],choices=[dict(index=0,message=dict(role='assistant',content=text),finish_reason='length' if len(output)>=maximum else ('time_limit' if time.perf_counter()-started>=300 else 'stop'))],
                    usage=dict(prompt_tokens=n,completion_tokens=len(output),total_tokens=n+len(output)))
                record=dict(request=payload,response=result,rendered_prompt=prompt,latency_seconds=time.perf_counter()-started,peak_memory_allocated=torch.cuda.max_memory_allocated(0))
                with (out/'requests.jsonl').open('a') as stream:stream.write(json.dumps(record,ensure_ascii=True)+'\n');stream.flush();os.fsync(stream.fileno())
            else:raise ValueError('Unsupported endpoint')
        except Exception as exc:
            status=400;result=dict(error=repr(exc))
            with (out/'errors.jsonl').open('a') as stream:stream.write(json.dumps(dict(path=self.path,error=repr(exc),request=payload))+'\n')
        body=json.dumps(result,ensure_ascii=True).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
print('READY',json.dumps(identity),flush=True)
(out/'ready.json').write_text(json.dumps(dict(pid=os.getpid(),ready=True)))
HTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
