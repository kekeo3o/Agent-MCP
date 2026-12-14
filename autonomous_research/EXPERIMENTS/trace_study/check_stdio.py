"""Compare the two installed server releases through actual MCP SDK v1 stdio discovery."""
import asyncio
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from paired_prompt import HERE, LAB, digest, write_json


async def check(runtime):
    node = LAB / "runtime/node" / ("node.exe" if os.name == "nt" else "bin/node")
    server = runtime / "node_modules/@modelcontextprotocol/server-filesystem/dist/index.js"
    env = {k:v for k,v in os.environ.items() if k.upper() in {"PATH","SYSTEMROOT","TEMP","TMP","WINDIR"}}
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"example.txt"
        settings = StdioServerParameters(command=str(node),args=[str(server),tmp],env=env)
        async with stdio_client(settings) as (reader,writer):
            async with ClientSession(reader,writer) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                schemas = {t.name:t.inputSchema for t in tools}
                value = str(path)
                results = {}
                for label,name,args in [
                    ("write","write_file",{"path":value,"content":"abc\ndef\n"}),
                    ("typed_read","read_text_file",{"path":value,"head":1}),
                    ("bad_read","read_text_file",{"path":value,"head":"1"}),
                    ("bad_edit","edit_file",{"path":value,"edits":'[]'}),
                    ("typed_edit","edit_file",{"path":value,"edits":[{"oldText":"abc","newText":"xyz"}]}),
                ]:
                    reply = await session.call_tool(name,args)
                    results[label] = {"isError":bool(reply.isError),
                                      "text":reply.content[0].text.replace(tmp,"[temporary]")}
                survived = path.read_text() == "xyz\ndef\n"
    assert survived and results["typed_read"]["text"].strip()=="abc"
    assert {k for k,v in results.items() if v["isError"]} == {"bad_read","bad_edit"}
    return {"schemas":schemas, "test_results":results, "correct_final_file":survived,
            "lock_sha256":digest((runtime/"package-lock.json").read_bytes())}


async def main():
    output = {}
    for name,path in [("installed",LAB/"runtime/filesystem"),("pinned",HERE/"filesystem-zod3")]:
        output[name] = await check(path)
    needed = {"read_text_file":{"head","path"},"edit_file":{"path","edits"},"write_file":{"path","content"}}
    assert all(fields <= set(output["pinned"]["schemas"][name]["properties"]) for name,fields in needed.items())
    write_json(HERE/"stdio_schema_control.json",output)
    print("Read/write/type controls passed for both servers; fixed runtime advertises typed signatures.")


if __name__ == "__main__":
    asyncio.run(main())
