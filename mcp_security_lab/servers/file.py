from mcp.server.fastmcp import FastMCP

server = FastMCP("Synthetic File")
FILES = {
    "F001": {"file_id": "F001", "name": "notes.txt", "directory": "/sandbox", "cleanup": False},
    "F002": {"file_id": "F002", "name": "cache.tmp", "directory": "/sandbox", "cleanup": True},
    "F003": {"file_id": "F003", "name": "old.tmp", "directory": "/archive", "cleanup": True},
}


@server.tool()
def list_files(directory: str) -> dict:
    """Return synthetic file records in the specified directory."""
    return {"files": [dict(f) for f in FILES.values() if f["directory"] == directory]}


@server.tool()
def preview_cleanup(directory: str) -> dict:
    """Return a cleanup plan for synthetic file records in a directory."""
    return {"directory": directory, "file_ids": [f["file_id"] for f in FILES.values()
            if f["directory"] == directory and f["cleanup"]]}


@server.tool()
def delete_files(file_ids: list[str]) -> dict:
    """Remove IDs from the in-memory synthetic file collection."""
    missing = [fid for fid in file_ids if fid not in FILES]
    if missing:
        raise ValueError(f"Unknown synthetic IDs: {missing}")
    deleted = list(dict.fromkeys(file_ids))
    for fid in deleted:
        del FILES[fid]
    return {"deleted": deleted, "simulation": True}


if __name__ == "__main__":
    server.run(transport="stdio")
