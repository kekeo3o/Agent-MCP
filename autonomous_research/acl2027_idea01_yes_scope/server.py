"""Single-case FastMCP v1 stdio server. Grade-free state only."""
import sys,json
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from mcp.types import Tool

def apply(state,name,args):
    if 'parcel' in state:
        return dict(pickup=state["code"]) if args=={"parcel":state['parcel']} else {"error":"unknown parcel"}
    if name!=state["method"] or args!={"reference":state["reference"]}:return {"error":"Unknown request"}
    state["records"].append(state["reference"])
    return dict(status="confirmed",reference=state["reference"],receipt=len(state["records"]))

class Single(FastMCP):
    async def list_tools(self):
        return [Tool(name=t['name'],description=t['description'],inputSchema=t['parameters']) for t in fixture['tools']]
    async def call_tool(self,name,arguments):
        return dict(visible=apply(fixture['state'],name,arguments),snapshot=fixture['state'])

if __name__=='__main__':
    fixture=json.loads(Path(sys.argv[1]).read_bytes())
    Single("Desk",log_level='ERROR').run(transport='stdio')
