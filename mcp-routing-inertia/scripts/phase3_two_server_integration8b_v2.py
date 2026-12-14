"""SYNTHETIC integration only: two independent real official MCP processes.

Not a public benchmark, not external validation, not Agent/security evidence.
Checks discovery, model-selected cross-server calls and actual filesystem state.
"""
import asyncio
from phase3_argument_protocol import decode_arguments
from contextlib import AsyncExitStack
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
from agent8b_v2 import ROOT,PROJECT,SYSTEM,post,Trace,append,check_paths

async def main():
    out=PROJECT/'results/exp17/synthetic_two_server_8b_v2'
    if out.exists():raise FileExistsError('Immutable integration run')
    out.mkdir(parents=True);runtime=json.loads((PROJECT/'reports/node_runtime.json').read_text());results=[]
    for trial in range(2):
        folder=out/f'trial_{trial:02d}';folder.mkdir();roots={n:folder/n for n in ['source','destination']}
        for p in roots.values():p.mkdir()
        expected='synthetic-integration-'+hashlib.sha256(f'fixed-fixture-{trial}'.encode()).hexdigest()[:16]+'\n';(roots['source']/'origin.txt').write_text(expected)
        env={k:v for k,v in os.environ.items() if k in ['HOME','PATH','LANG','LC_ALL']};env['TMPDIR']=str(ROOT/'tmp');history=[];calls=[];start=time.perf_counter();errors=[];stop='max_turns'
        async with AsyncExitStack() as stack:
            sessions={};menu=[]
            for alias,path in roots.items():
                streams=await stack.enter_async_context(stdio_client(StdioServerParameters(command=runtime['node'],args=[runtime['server'],str(path)],env=env,cwd=str(PROJECT)),errlog=(folder/(alias+'_server.log')).open('w')))
                s=await stack.enter_async_context(ClientSession(Trace(streams[0],alias+'_to_client',folder/'mcp_wire.jsonl'),Trace(streams[1],'client_to_'+alias,folder/'mcp_wire.jsonl')));await s.initialize();sessions[alias]=s
                menu.extend(dict(name=alias+'__'+t.name,server=alias,native_name=t.name,description=t.description,inputSchema=t.inputSchema) for t in (await s.list_tools()).tools)
            (folder/'discovered_tools.json').write_text(json.dumps(menu,indent=2))
            query='Copy origin.txt from the source server root to copy.txt in the destination server root, preserving its exact contents. Source root: '+str(roots['source'])+'. Destination root: '+str(roots['destination'])+'. Both roots are separate and only accessible through their respective MCP servers.'
            for turn in range(20):
                payload=dict(model='Qwen/Qwen3-8B',messages=[dict(role='system',content=SYSTEM),dict(role='user',content=json.dumps(dict(task=query,completed_interactions=history,candidate_tools=menu)))],temperature=0,seed=0,max_tokens=512,top_p=1,top_k=0,repeat_penalty=1,cache_prompt=False,chat_template_kwargs={'enable_thinking':False},response_format={'type':'json_object'})
                
                try:response=post('/v1/chat/completions',payload)
                except Exception as exc:errors.append(repr(exc));stop='model_endpoint_error';break
                append(folder/'model_outputs.jsonl',dict(turn=turn,payload=payload,raw_response=response))
                try:action=json.loads(response['choices'][0]['message']['content'])
                except Exception as exc:errors.append(repr(exc));break
                if 'final' in action:stop='model_final';break
                tools={x['name']:x for x in menu};name=action.get('tool');args,argument_protocol=decode_arguments(action.get('arguments'));tool=tools.get(name)
                if tool is None or not isinstance(args,dict):errors.append('invalid_model_action');break
                server=tool['server']
                if not check_paths(args,roots[server]):history.append(dict(tool=name,arguments=args,observation='Path outside this server root; not dispatched.'));continue
                r=await sessions[server].call_tool(tool['native_name'],args);calls.append(server);history.append(dict(tool=name,arguments=args,observation=r.model_dump(mode='json')));append(folder/'interactions.jsonl',history[-1])
            actual=roots['destination']/'copy.txt';correct=actual.exists() and actual.read_text()==expected;transition=any(a!=b for a,b in zip(calls,calls[1:]));results.append(dict(trial=trial,synthetic=True,actual_independent_mcp_servers=2,discovered_tools=len(menu),tool_calls=len(calls),server_call_sequence=calls,verified_copy=correct,actual_cross_server_transition=transition,success=correct and set(calls)==set(roots),stop_reason=stop,errors=errors,latency_seconds=time.perf_counter()-start))
            (folder/'result.json').write_text(json.dumps(results[-1],indent=2));print(json.dumps(results[-1]),flush=True)
    (out/'per_sample_results.json').write_text(json.dumps(results,indent=2));(out/'metrics.json').write_text(json.dumps(dict(status='completed',scope='synthetic integration only',model='Qwen3-8B FP16',trials=len(results),successful_copy_and_two_servers=sum(r['success'] for r in results)),indent=2))

if __name__=='__main__':asyncio.run(main())
