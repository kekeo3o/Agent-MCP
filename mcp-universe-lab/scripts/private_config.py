"""Resolve the private PCL credential without exporting it to child processes."""
import os
from pathlib import Path

from dotenv import dotenv_values


def pcl_key():
    if key := os.getenv("PCL_API_KEY"):
        return key
    home = Path.home() if os.name == "nt" else Path.home() / "txk"
    path = Path(os.getenv("MCP_UNIVERSE_PCL_ENV", home / ".config/mcp-universe-pcl/.env"))
    key = dotenv_values(path, interpolate=False).get("PCL_API_KEY")
    if not key:
        raise ValueError("Missing private PCL configuration")
    return key
