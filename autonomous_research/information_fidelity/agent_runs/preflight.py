"""Exercise each isolated MCP fixture through its real v1 stdio interface."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from prepare import HERE, digest, write
from run import serve_fixture


async def main():
    records = {}
    for arm in ["original","repaired","neutral_w0","neutral_w1"]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            kind, truth = serve_fixture(root, arm)
            params = StdioServerParameters(command=sys.executable, args=[str(HERE/"server.py"), str(root), kind])
            async with stdio_client(params) as (read, writer):
                async with ClientSession(read, writer) as session:
                    await session.initialize()
                    menu = [item.model_dump(mode="json") for item in (await session.list_tools()).tools]
                    if kind == "project":
                        sources = await session.call_tool("list_imports", {})
                        manifest = await session.call_tool("read_manifest", {})
                        initial = (root/"requirements.txt").read_bytes()
                        change = await session.call_tool("append_requirements", {"entries":["fixture-check-only"]})
                        records[arm] = {"menu":menu, "initial_sha256":digest(initial),
                            "imports_delivered":not sources.isError and bool(sources.content),
                            "manifest_received":not manifest.isError and bool(manifest.content),
                            "isolated_append_verified":not change.isError and "fixture-check-only" in (root/"requirements.txt").read_text("utf8")}
                    else:
                        result = await session.call_tool("lookup_order", {"order_id":"ORD005","field":"account_status"})
                        records[arm] = {"menu":menu, "returned":result.content[0].text, "truth":truth,
                                        "matches":not result.isError and result.content[0].text==truth}
    assert records["original"]==records["repaired"]
    assert all(records[arm]["matches"] for arm in ["neutral_w0","neutral_w1"])
    assert records["neutral_w0"]["menu"]==records["neutral_w1"]["menu"]
    write(HERE/"mcp_preflight.json",records)


if __name__=="__main__":
    asyncio.run(main())
