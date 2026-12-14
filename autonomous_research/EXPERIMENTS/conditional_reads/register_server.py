"""Read-only MCP server for two fictional test units."""
import argparse
from typing import Literal
from mcp.server.fastmcp import FastMCP

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("alder", choices=["PASS", "FAIL", "UNKNOWN"])
    parser.add_argument("birch", choices=["PASS", "FAIL", "UNKNOWN"])
    states = parser.parse_args()
    register = {"Alder": states.alder, "Birch": states.birch}
    server = FastMCP("Quality register")

    @server.tool()
    def read_status(unit: Literal["Alder", "Birch"]) -> str:
        """Return the selected unit's current inspection status from the register."""
        return register[unit]

    server.run(transport="stdio")
