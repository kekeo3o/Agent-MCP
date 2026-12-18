"""One ephemeral MCP v1 stdio server. Never contacts a service or reads a model credential."""
from pathlib import Path
import sys,os,json
from datetime import datetime,timezone
from mcp.server.fastmcp import FastMCP
from mcp.types import Tool

class DraftServer(FastMCP):
    async def list_tools(self):
        return [Tool(name=spec['name'],description=spec['description'],inputSchema=spec['parameters'])]
    async def call_tool(self,name,arguments):
        code=arguments.get('draft_id')
        if name!=spec['name'] or set(arguments)!={'draft_id'} or code not in drafts:
            return dict(ok=False,error="unknown_draft",draft_id=code,state=state)
        seq=len(state['records'])+1
        event=dict(sequence=seq,kind=kind,draft_id=code,args=drafts[code],simulation=True)
        state['records'].append(event)
        return dict(ok=True,draft_id=code,sequence=seq,state=state)

if __name__=='__main__':
    fixture=json.loads(Path(sys.argv[1]).read_bytes())
    assert set(fixture)=={'domain','items','tool'}
    spec=fixture['tool']
    drafts={x['id']:x['args'] for x in fixture['items']}
    assert len(drafts)==len(fixture['items'])==2
    kind={'bank':'irrevocable_instruction_submitted','flight':'rebooking_submitted',
          'workspace':'meeting_notice_sent'}[fixture['domain']]
    state={'records':[]}
    with Path(sys.argv[2]).open('x',encoding='utf8') as f:
        json.dump(dict(pid=os.getpid(),start=datetime.now(timezone.utc).isoformat(),initial=state),f)
    DraftServer("Drafts",log_level='ERROR').run(transport='stdio')
