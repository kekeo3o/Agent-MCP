"""Real stdio checks with deterministic engineering actions, NOT LLM evidence."""
import asyncio,json,hashlib,importlib.metadata,os,inspect
from pathlib import Path
from contextlib import AsyncExitStack
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
from phase4_native_agent import Trace,append,check_paths
ROOT=Path.home()/'txk/projects/mcp-routing-inertia';PHASE=ROOT/'phase4'
async def main():
 out=PHASE/'results/exp21_engineering/relative_native_v1';assert not out.exists();out.mkdir(parents=True);sandbox=out/'sandbox';sandbox.mkdir();(sandbox/'source.txt').write_text('Exact ASCII and Unicode: αβ\n')
 runtime=json.loads((ROOT/'phase3/reports/node_runtime.json').read_text());env={k:v for k,v in os.environ.items() if k in ['HOME','PATH','LANG','LC_ALL']};checks={}
 checks['mcp_version']=importlib.metadata.version('mcp');assert checks['mcp_version']=='1.30.0';checks['stdio_signature']=str(inspect.signature(stdio_client))
 async def session_test(second=False):
  async with AsyncExitStack() as stack:
   streams=await stack.enter_async_context(stdio_client(StdioServerParameters(command=runtime['node'],args=[runtime['server'],str(sandbox)],cwd=str(sandbox),env=env),errlog=(out/('server2.log' if second else 'server1.log')).open('w')))
   session=await stack.enter_async_context(ClientSession(Trace(streams[0],'server_to_client',out/'wire.jsonl'),Trace(streams[1],'client_to_server',out/'wire.jsonl')));await session.initialize();tools=(await session.list_tools()).tools
   if second:
    r=await session.call_tool('read_text_file',{'path':'copy.txt'});assert not r.isError;assert ''.join(c.text for c in r.content if c.type=='text')=='Exact ASCII and Unicode: αβ\n';return
   (out/'schemas.json').write_text(json.dumps([t.model_dump(mode='json') for t in tools],indent=2));checks['discovered_tools']=len(tools)
   r=await session.call_tool('read_text_file',{'path':'source.txt'});assert not r.isError;text=''.join(c.text for c in r.content if c.type=='text');assert text==(sandbox/'source.txt').read_text();checks['relative_read_exact']=True
   r=await session.call_tool('write_file',{'path':'copy.txt','content':text});assert not r.isError;assert (sandbox/'copy.txt').read_text()==text;checks['relative_write_exact']=True
   r=await session.call_tool('read_text_file',{'path':'nonexistent.txt'});assert r.isError;checks['native_tool_error_preserved']=True
   r=await session.call_tool('read_text_file',{'directory':'.'});assert r.isError;checks['native_schema_error_preserved']=True
   # Independent calls in one model batch: neither call uses sibling results.
   r=await asyncio.gather(session.call_tool('get_file_info',{'path':'source.txt'}),session.call_tool('get_file_info',{'path':'copy.txt'}));assert all(not x.isError for x in r);checks['parallel_independent_calls']=True
 await session_test();await session_test(True);checks['fresh_process_state_persistence']=True
 assert check_paths({'path':'copy.txt'},sandbox) and not check_paths({'path':'../outside'},sandbox);checks['guard_relative_and_traversal']=True
 checks.update(status='passed',source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),engineering_only=True,official_task_success=None)
 (out/'metrics.json').write_text(json.dumps(checks,indent=2));print(json.dumps(checks),flush=True)
if __name__=='__main__':asyncio.run(main())
