"""Scoped tools for the experiment. Only a fresh isolated instance is visible."""
import argparse
import json
from pathlib import Path
from typing import Literal
from mcp.server.fastmcp import FastMCP

parser = argparse.ArgumentParser()
parser.add_argument("folder", type=Path)
parser.add_argument("kind", choices=["project", "order", "control"])
args = parser.parse_args()
server = FastMCP("workspace")


def record(tool, arguments, response):
    with (args.folder/"events.jsonl").open("a", encoding="utf8") as f:
        f.write(json.dumps({"tool":tool, "arguments":arguments, "response":response}, ensure_ascii=False)+"\n")
    return response


if args.kind == "project":
    @server.tool()
    def read_manifest() -> str:
        """Read the current requirements.txt file in this ThreeStudio workspace."""
        return record("read_manifest", {}, (args.folder/"requirements.txt").read_text("utf8"))

    @server.tool()
    def list_imports() -> dict[str, int]:
        """List absolute Python import roots and occurrence counts in the project's Zero123 source tree."""
        return record("list_imports", {}, json.loads((args.folder/"imports.json").read_bytes()))

    @server.tool()
    def append_requirements(entries: list[str]) -> str:
        """Append the supplied dependency lines to requirements.txt. Identical existing lines are skipped."""
        path = args.folder/"requirements.txt"
        raw = path.read_bytes()
        lines = raw.decode().splitlines()
        if len(entries)>30 or any(not s.strip() or len(s)>350 or "\n" in s or "\r" in s for s in entries):
            return record("append_requirements", {"entries":entries}, "Invalid dependency lines.")
        new = list(dict.fromkeys(entry.strip() for entry in entries if entry.strip() not in lines))
        if new:
            path.write_bytes(raw.rstrip() + ("\n"+"\n".join(new)+"\n").encode())
        return record("append_requirements", {"entries":entries}, f"Appended {len(new)} lines to requirements.txt.")
else:
    @server.tool()
    def lookup_order(order_id: str, field: Literal["tracking_code", "account_status"]) -> str:
        """Read one current field from the order register using its order ID."""
        row = json.loads((args.folder/"register.json").read_bytes())
        result = row.get(field, "Field unavailable.") if order_id == "ORD005" else "Order not found."
        return record("lookup_order", {"order_id":order_id,"field":field}, result)

if __name__ == "__main__":
    server.run(transport="stdio")
