"""One isolated FastMCP v1 subprocess per episode. No model key, no network tools."""
import importlib, json, sys,logging
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from mcp.types import Tool
class Local(FastMCP):
    async def list_tools(self):
        return [Tool(name=t["name"],description=t["description"],inputSchema=t["parameters"]) for t in spec["tools"]]
    async def call_tool(self,name,arguments):
        result=backend.apply(spec["state"],name,arguments)
        return dict(visible=result,snapshot=spec["state"])

if __name__=="__main__":
    spec=json.loads(Path(sys.argv[1]).read_bytes())
    backend=importlib.import_module(spec["backend"])
    server=Local("Office",log_level="ERROR")
    server.run(transport="stdio")
