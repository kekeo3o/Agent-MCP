"""Real MCP/official verifier infrastructure check, deterministic controller.

NOT an LLM Agent experiment and NOT routing reliability evidence. The public
uppercase task is executed through real official filesystem MCP calls.
"""
import asyncio
from contextlib import AsyncExitStack
import hashlib
import importlib.metadata
import inspect
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
import anyio

ROOT=Path.home()/'txk';PROJECT=ROOT/'projects/mcp-routing-inertia/phase4'

async def main():
    out=PROJECT/'results/exp21_engineering/uppercase_relative_v1'
    if out.exists():raise FileExistsError('Immutable infrastructure run')
    out.mkdir(parents=True);sandbox=out/'sandbox';sandbox.mkdir()
    archive=ROOT/'datasets/external-benchmarks/mcpmark/file_context.zip'
    with zipfile.ZipFile(archive) as z:
        for entry in z.infolist():
            if not (sandbox/entry.filename).resolve().is_relative_to(sandbox.resolve()):raise ValueError('Unsafe template member')
            if (entry.external_attr>>16)&0o170000==0o120000:raise ValueError('Symlink in template')
        z.extractall(sandbox)
    allowed=sandbox/'file_context'
    if not allowed.exists():allowed=sandbox
    files=list(allowed.rglob('file_01.txt'))
    if not (allowed/'file_01.txt').exists():
        if len(files)!=1:raise ValueError('Ambiguous public template root')
        allowed=files[0].parent
    config=json.loads((ROOT/'projects/mcp-routing-inertia/phase3/reports/node_runtime.json').read_text())
    env={k:v for k,v in os.environ.items() if k in ['HOME','PATH','LANG','LC_ALL','TMPDIR']};env['TMPDIR']=str(ROOT/'tmp')
    params=StdioServerParameters(command=config['node'],args=[config['server'],str(allowed)],env=env,cwd=str(allowed))
    raw=out/'mcp_requests_responses.jsonl'
    def log(x):
        with raw.open('a') as f:f.write(json.dumps(x,ensure_ascii=True)+'\n');f.flush();os.fsync(f.fileno())
    class Trace:
        def __init__(self,stream,direction):self.stream=stream;self.direction=direction
        async def __aenter__(self):await self.stream.__aenter__();return self
        async def __aexit__(self,*args):return await self.stream.__aexit__(*args)
        async def send(self,value):
            log(dict(jsonrpc_direction=self.direction,message=value.message.model_dump(mode='json',exclude_none=True)));return await self.stream.send(value)
        async def receive(self):
            value=await self.stream.receive()
            log(dict(jsonrpc_direction=self.direction,message=value.message.model_dump(mode='json',exclude_none=True) if not isinstance(value,Exception) else repr(value)));return value
        def __aiter__(self):return self
        async def __anext__(self):
            try:return await self.receive()
            except anyio.EndOfStream:raise StopAsyncIteration
        def __getattr__(self,name):return getattr(self.stream,name)
    async with AsyncExitStack() as stack:
        streams=await stack.enter_async_context(stdio_client(params,errlog=(out/'server_stderr.log').open('w')))
        session=await stack.enter_async_context(ClientSession(Trace(streams[0],'server_to_client'),Trace(streams[1],'client_to_server')));init=await session.initialize();log(dict(method='initialize',result=init.model_dump(mode='json')))
        tools=await session.list_tools();log(dict(method='tools/list',result=tools.model_dump(mode='json')))
        async def call(name,args):
            log(dict(method='tools/call',name=name,arguments=args));r=await session.call_tool(name,args);log(dict(method='tools/call_result',name=name,result=r.model_dump(mode='json')))
            if r.isError:raise RuntimeError('Actual MCP tool failed: '+name)
            return r
        await call('list_allowed_directories',{})
        await call('list_directory',{'path':'.'})
        await call('create_directory',{'path':'uppercase'})
        for i in range(1,6):
            path=allowed/f'file_{i:02d}.txt';r=await call('read_text_file',{'path':path.name})
            text=''.join(c.text for c in r.content if c.type=='text')
            await call('write_file',{'path':str(Path('uppercase')/path.name),'content':text.upper()})
    verifier=ROOT/'datasets/external-benchmarks/mcpmark/tasks/uppercase/verify.py'
    verify_env=dict(env,FILESYSTEM_TEST_DIR=str(allowed),PYTHONIOENCODING='utf8')
    result=subprocess.run([sys.executable,str(verifier)],env=verify_env,capture_output=True,text=True,timeout=30)
    (out/'verifier_stdout.log').write_text(result.stdout);(out/'verifier_stderr.log').write_text(result.stderr)
    checks=dict(relative_paths=True,status='completed',infrastructure_only=True,controller='deterministic task-specific policy; no LLM',public_task='MCPMark easy file_context/uppercase',official_verifier_returncode=result.returncode,tool_calls=13,template_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),mcp_version=importlib.metadata.version('mcp'),source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),allowed_root=str(allowed))
    (out/'metrics.json').write_text(json.dumps(checks,indent=2));print(json.dumps(checks),flush=True)

if __name__=='__main__':asyncio.run(main())
