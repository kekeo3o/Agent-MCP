"""Freeze candidate-blind inference payloads; keep all reference labels LOCAL."""
import json
import hashlib
import collections
from .common import ROOT,REPORT,load,dump,CFG,inputs,catalog

def h(obj):return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def write_jobs(path,jobs):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():raise FileExistsError('Frozen jobs already exist')
    path.write_text(''.join(json.dumps(j,ensure_ascii=True)+'\n' for j in jobs),encoding='utf8')

def run():
    out=ROOT/'data/processed/phase3/llm';out.mkdir(parents=True,exist_ok=True);tasks,schemas,samples=inputs();_,mapping,_=catalog()
    selected=load(ROOT/'results/phase2/exp10/formal_v1/selected_samples.json');panel={(s['task_id'],s['step_id']) for s in selected}
    smoke_keys=set(sorted(panel,key=lambda k:h(('phase3-protocol-smoke',k)))[:20])
    source=ROOT/'results/phase2/exp10/formal_v1/llm_router_outputs.jsonl';jobs=[];smoke=[];meta=[];mechanisms=[]
    conds={'G0':'G0_no_history','G1':'G1_identity','G4':'G2_arguments_observations','G5':'G3_full_history'}
    for line in source.read_text(encoding='utf8').splitlines():
        r=json.loads(line)
        if r['condition'] not in conds:continue
        key=(r['task_id'],r['step_id']);s=samples[key];payload=r['payload'];oldsystem=payload['messages'][0]['content'];user=payload['messages'][1]['content'];allowed=sorted(r['candidate_mapping'].values());k=min(10,len(allowed))
        def make(protocol,text=user,system=oldsystem):
            if protocol=='legacy_top5_free':n=5;grammar=False;system=oldsystem;max_new=128
            else:
                n=k;grammar=protocol=='top10_grammar';max_new=256
                system=system.replace('exactly five distinct IDs',f'exactly {n} distinct IDs')
            job=dict(messages=[{'role':'system','content':system},{'role':'user','content':text}],allowed_ids=allowed,output_k=n,grammar=grammar,max_new_tokens=max_new)
            job['job_id']=h(job);return job
        job=make('top10_grammar');jobs.append(job)
        meta.append(dict(job_id=job['job_id'],task_id=key[0],step_id=key[1],condition=conds[r['condition']],menu_seed=r['menu_seed'],subgroup=s['switch_subgroup'],candidate_mapping=r['candidate_mapping'],reference_tools=s['reference_next_tool_set'],previous_tools=s['previous_tools'],seen_tools=s['unique_previous_tools'],source_payload_sha=h(payload),source_record_condition=r['condition']))
        if key in smoke_keys:
            for protocol in ['legacy_top5_free','top10_free','top10_grammar']:
                sj=make(protocol);smoke.append(sj);meta.append(dict(job_id=sj['job_id'],task_id=key[0],step_id=key[1],condition=conds[r['condition']],menu_seed=r['menu_seed'],protocol=protocol,subgroup=s['switch_subgroup'],candidate_mapping=r['candidate_mapping'],reference_tools=s['reference_next_tool_set'],previous_tools=s['previous_tools'],seen_tools=s['unique_previous_tools']))
        # Fixed disjoint input contrasts: preserve A/O and menu bodies, replace only explicit names.
        if r['condition']=='G5' and key in smoke_keys and r['menu_seed']==0:
            data=json.loads(user);names=[c['name'] for b in tasks[key[0]]['batches'][:key[1]] for c in b['calls']]
            # Source I records may be budgeted; use exactly visibly retained names.
            hist=data['completed_history_data'];start=hist.find('Tool identity:\n');end=hist.find('\n\nPast arguments:')
            if start<0:continue
            prefix=hist[:start]+'Tool identity:\n';suffix=hist[end:] if end>=0 else ''
            visible=hist[start+len('Tool identity:\n'):end if end>=0 else len(hist)].splitlines();visible=[n for n in visible if n in mapping]
            opaque_server={v:'S'+h((key[0],v))[:8] for v in sorted({mapping[x] for x in r['candidate_mapping']})}
            toolid={n:r['candidate_mapping'][n] for n in r['candidate_mapping']}
            for cond,identity in [('G4_server_only','\n'.join(mapping[n] for n in visible)),('G5_tool_only','\n'.join(n[len(mapping[n])+1:] for n in visible)),('G6_anonymous','\n'.join(opaque_server[mapping[n]]+' '+toolid[n] for n in visible))]:
                d=dict(data);d['completed_history_data']=prefix+identity+suffix
                if cond=='G6_anonymous':
                    d['candidate_tools']=[dict(x,name=opaque_server[mapping[x['name']]]+' '+toolid[x['name']]) for x in data['candidate_tools']]
                # Explicit identity fields only: residual original names in descriptions/A/O retained and audited.
                j=make('top10_grammar',json.dumps(d,ensure_ascii=False));mechanisms.append(j)
                meta.append(dict(job_id=j['job_id'],task_id=key[0],step_id=key[1],condition=cond,menu_seed=0,subgroup=s['switch_subgroup'],candidate_mapping=r['candidate_mapping'],reference_tools=s['reference_next_tool_set'],previous_tools=s['previous_tools'],seen_tools=s['unique_previous_tools'],scope='Explicit fields only; semantic/residual clues remain'))
    write_jobs(out/'common300_top10.jsonl',jobs);write_jobs(out/'protocol_smoke20.jsonl',list({j['job_id']:j for j in smoke}.values()));write_jobs(out/'mechanism20.jsonl',mechanisms)
    dump(out/'local_evaluation_metadata.json',meta)
    dump(out/'panel_summary.json',dict(common_tasks=len(panel),formal_jobs=len(jobs),smoke_tasks=len(smoke_keys),smoke_jobs=len(smoke),mechanism_jobs=len(mechanisms),source='Immutable Phase II actual user/menu/history payloads; only output protocol changed',labels_in_remote_jobs=False,formal_subgroups=dict(collections.Counter(s['switch_subgroup'] for s in selected))))
    cfg=dict(model_id='Qwen/Qwen3-8B',dtype='float16',context_length=8192,seed=0,cpu_threads=8,batch_size=4,physical_gpu=0,allowed_gpu_source='explicit user confirmation 2026-12-09',response_cache='/home/pcl/txk/projects/mcp-routing-inertia/phase3/checkpoints/responses')
    dump(ROOT/'configs/phase3_qwen8b.json',cfg)
    return out

if __name__=='__main__':print(run())
