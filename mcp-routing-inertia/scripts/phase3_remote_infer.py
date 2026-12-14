"""Project-scoped, resumable local Transformers inference on one authorized GPU.

No tool execution or external model API. Jobs contain messages and opaque IDs,
never reference labels. Each first output, including failures, is fsynced.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import time

class RankingGrammar:
    def __init__(self,tokenizer,allowed,k,prompt_length):
        self.tok=tokenizer;self.k=k;self.start=prompt_length
        self.intro=tokenizer.encode('{"ranked_tool_ids":[',add_special_tokens=False)
        self.options={x:tokenizer.encode(json.dumps(x),add_special_tokens=False) for x in allowed}
        self.sep=tokenizer.encode(',',add_special_tokens=False);self.end=tokenizer.encode(']}',add_special_tokens=False)
    def __call__(self,batch_id,input_ids):
        tokens=input_ids.tolist()[self.start:];cursor=0
        def fixed(seq):
            nonlocal cursor
            remainder=tokens[cursor:]
            if len(remainder)<len(seq):
                if remainder!=seq[:len(remainder)]:raise ValueError('Grammar state mismatch')
                return [seq[len(remainder)]]
            if remainder[:len(seq)]!=seq:raise ValueError('Grammar fixed-token mismatch')
            cursor+=len(seq);return None
        next_=fixed(self.intro)
        if next_ is not None:return next_
        used=set()
        for i in range(self.k):
            if i:
                next_=fixed(self.sep)
                if next_ is not None:return next_
            rem=tokens[cursor:];choices={x:seq for x,seq in self.options.items() if x not in used}
            complete=[x for x,seq in choices.items() if len(rem)>=len(seq) and rem[:len(seq)]==seq]
            if complete:
                if len(complete)!=1:raise ValueError('Ambiguous ID grammar')
                x=complete[0];cursor+=len(choices[x]);used.add(x)
            else:
                allowed={seq[len(rem)] for seq in choices.values() if len(rem)<len(seq) and seq[:len(rem)]==rem}
                if not allowed:raise ValueError('No legal ID token')
                return sorted(allowed)
        next_=fixed(self.end)
        return next_ if next_ is not None else [self.tok.eos_token_id]

def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def infer_batch(model,tok,jobs,cfg):
    import torch
    begun=time.perf_counter(); rendered=[];ns=[];records=[]
    kwargs={'enable_thinking':False} if 'qwen' in cfg['model_id'].lower() else {}
    for job in jobs:
        text=tok.apply_chat_template(job['messages'],tokenize=False,add_generation_prompt=True,**kwargs)
        rendered.append(text);ns.append(len(tok.encode(text,add_special_tokens=False)))
    tok.padding_side='left'
    if tok.pad_token_id is None:tok.pad_token=tok.eos_token
    tokens=tok(rendered,return_tensors='pt',padding=True,add_special_tokens=False).to('cuda:0');width=tokens['input_ids'].shape[1]
    error=None;generated=None
    try:
        if width+jobs[0]['max_new_tokens']>cfg['context_length']:raise ValueError('Explicit input context overflow')
        if any(j['grammar']!=jobs[0]['grammar'] or j['max_new_tokens']!=jobs[0]['max_new_tokens'] for j in jobs):raise ValueError('Inconsistent batch generation protocol')
        grammars=[RankingGrammar(tok,j['allowed_ids'],j['output_k'],width) for j in jobs] if jobs[0]['grammar'] else None
        with torch.inference_mode():
            generated=model.generate(**tokens,max_new_tokens=jobs[0]['max_new_tokens'],do_sample=False,pad_token_id=tok.pad_token_id,prefix_allowed_tokens_fn=(lambda b,ids:grammars[b](b,ids)) if grammars else None)
    except Exception as exc:error={'type':type(exc).__name__,'message':str(exc)}
    duration=time.perf_counter()-begun
    for i,job in enumerate(jobs):
        result=generated[i,width:].tolist() if generated is not None else []
        eos=model.generation_config.eos_token_id
        eos=set(eos if isinstance(eos,list) else [eos])|{tok.eos_token_id}
        endings=[j for j,x in enumerate(result) if x in eos]
        if endings:result=result[:min(endings)+1]
        records.append(dict(job_id=job['job_id'],raw_output=tok.decode(result,skip_special_tokens=True),error=error,latency_seconds=duration,
            batch_latency_seconds=duration,batch_size=len(jobs),amortized_latency_seconds=duration/len(jobs),prompt_tokens=ns[i],padded_prompt_tokens=width,
            rendered_prompt=rendered[i],rendered_prompt_sha256=hashlib.sha256(rendered[i].encode()).hexdigest(),
            completion_tokens=len(result),finish_reason='error' if error else 'length' if len(result)>=job['max_new_tokens'] else 'stop',
            peak_memory_allocated=torch.cuda.max_memory_allocated(0),created_unix=time.time(),input_sha256=hashlib.sha256(json.dumps(job,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),cache_hit=False))
    return records

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--model',required=True);parser.add_argument('--jobs',required=True);parser.add_argument('--out',required=True);parser.add_argument('--config',required=True);parser.add_argument('--resume',action='store_true');args=parser.parse_args()
    root=Path.home()/'txk'
    for var,relative in [('HF_HOME','cache/huggingface'),('TORCH_HOME','cache/torch'),('XDG_CACHE_HOME','cache'),('TMPDIR','tmp'),('CUDA_CACHE_PATH','cache/cuda'),('TRITON_CACHE_DIR','cache/triton'),('TORCHINDUCTOR_CACHE_DIR','cache/inductor')]:
        target=root/relative;target.mkdir(exist_ok=True,parents=True);os.environ[var]=str(target)
    os.environ.update(HF_HUB_DISABLE_IMPLICIT_TOKEN='1',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false')
    import torch
    from transformers import AutoTokenizer,AutoModelForCausalLM
    cfg=json.loads(Path(args.config).read_text());out=Path(args.out).resolve()
    if not out.is_relative_to(root):raise ValueError('Outputs must stay in txk')
    out.mkdir(parents=True,exist_ok=True);os.umask(0o077)
    identity=dict(config=cfg,jobs_sha256=sha(args.jobs),script_sha256=sha(__file__),model_manifest_sha256=sha(Path(args.model)/'download_manifest.json'))
    run=out/'run_config.json'
    if run.exists():
        if not args.resume or json.loads(run.read_text())['identity']!=identity:raise ValueError('Resume identity mismatch')
    else:
        run.write_text(json.dumps(dict(identity=identity,created_unix=time.time(),python=platform.python_version(),pid=os.getpid(),gpu_physical=os.environ.get('CUDA_VISIBLE_DEVICES'),dependencies={d.metadata['Name']:d.version for d in importlib.metadata.distributions()}),indent=2))
    all_jobs=[json.loads(l) for l in Path(args.jobs).read_text().splitlines() if l.strip()]
    unique={}
    for job in all_jobs:
        if job['job_id'] in unique and unique[job['job_id']]!=job:raise ValueError('Same job ID, different payload')
        unique[job['job_id']]=job
    jobs=list(unique.values())
    cache_root=Path(cfg.get('response_cache',str(root/'projects/mcp-routing-inertia/phase3/checkpoints/responses')))
    if not cache_root.resolve().is_relative_to(root):raise ValueError('Cache outside txk')
    cache_root.mkdir(parents=True,exist_ok=True)
    output=out/'outputs.jsonl';done={}
    if output.exists():
        for l in output.read_text().splitlines():
            r=json.loads(l)
            if r['job_id'] in done:raise ValueError('Duplicate checkpoint record')
            done[r['job_id']]=r
    torch.set_num_threads(cfg.get('cpu_threads',8));torch.manual_seed(cfg.get('seed',0))
    tok=AutoTokenizer.from_pretrained(args.model,local_files_only=True,trust_remote_code=False)
    if os.environ.get('CUDA_VISIBLE_DEVICES')!=str(cfg['physical_gpu']):raise RuntimeError('Explicit authorized single-GPU visibility required')
    model=AutoModelForCausalLM.from_pretrained(args.model,torch_dtype=torch.float16,device_map={'':'cuda:0'},attn_implementation='sdpa',local_files_only=True,trust_remote_code=False,use_safetensors=True).eval()
    model.generation_config.do_sample=False;model.generation_config.temperature=None;model.generation_config.top_p=None;model.generation_config.top_k=None
    env=dict(torch=torch.__version__,cuda=torch.version.cuda,gpu=torch.cuda.get_device_name(0),capability=torch.cuda.get_device_capability(0),bf16=torch.cuda.is_bf16_supported(),precision='float16',attention='sdpa backend auto; no FlashAttention dependency',memory_after_load=torch.cuda.memory_allocated(0))
    (out/'runtime_environment.json').write_text(json.dumps(env,indent=2));print(json.dumps(env),flush=True)
    pending=[]
    def persist(record):
        with output.open('a') as f:f.write(json.dumps(record,ensure_ascii=True)+'\n');f.flush();os.fsync(f.fileno())
        done[record['job_id']]=record
        (out/'progress.json').write_text(json.dumps(dict(completed=len(done),total=len(jobs),last_job=record['job_id'],pid=os.getpid(),updated_unix=time.time())))
    def flush():
        if not pending:return
        batch=[x[0] for x in pending]
        for record,(_,cache,cache_key) in zip(infer_batch(model,tok,batch,cfg),pending):
            record.update(cache_key=cache_key,physical_gpu=cfg['physical_gpu'],producer_pid=os.getpid(),producer_run=str(out));cache.write_text(json.dumps(record,ensure_ascii=True));persist(record)
        print('completed',len(done),'/',len(jobs),'batch_seconds',round(record['latency_seconds'],2),'error',record['error'],flush=True)
        pending.clear()
    for i,job in enumerate(jobs):
        if job['job_id'] in done:continue
        inference_config={k:v for k,v in cfg.items() if k not in ['physical_gpu','response_cache']}
        cache_key=hashlib.sha256(json.dumps(dict(job=job,model_sha=identity['model_manifest_sha256'],precision='float16',script_sha256=identity['script_sha256'],inference_config=inference_config,runtime={'torch':torch.__version__,'transformers':importlib.metadata.version('transformers')}),sort_keys=True).encode()).hexdigest()
        cache=cache_root/(cache_key+'.json')
        if cache.exists():
            record=json.loads(cache.read_text());record['cache_hit']=True
            persist(record)
            continue
        if pending and (pending[0][0]['grammar']!=job['grammar'] or pending[0][0]['max_new_tokens']!=job['max_new_tokens']):flush()
        pending.append((job,cache,cache_key))
        if len(pending)>=cfg.get('batch_size',1):flush()
    flush()
    (out/'completion.json').write_text(json.dumps(dict(status='completed' if len(done)==len(jobs) else 'incomplete',completed=len(done),total_unique_payloads=len(jobs),planned_evaluation_rows=len(all_jobs),finished_unix=time.time())))
    del model;torch.cuda.empty_cache()

if __name__=='__main__':main()
