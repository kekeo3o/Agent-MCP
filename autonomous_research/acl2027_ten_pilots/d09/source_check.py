"""Download missing public tool specifications only. Never connect to a tool server."""
import hashlib
import json
from pathlib import Path

import httpx

from .task import INDEX, VERSION

CACHE = Path(__file__).with_name(".cache")
CACHE.mkdir(exist_ok=True)
for name, spec in INDEX.items():
    path = CACHE / Path(spec["file"]).name
    if not path.exists():
        url = f"https://raw.githubusercontent.com/wwh0411/MCP-Flow/{VERSION}/{spec['file']}"
        blob = httpx.get(url, timeout=45).raise_for_status().content
        assert hashlib.sha256(blob).hexdigest() == spec["sha256"]
        with path.open("xb") as stream:
            stream.write(blob)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == spec["sha256"]
    tool = json.loads(path.read_bytes())[spec["index"]]
    schema = tool["parameters"]
    field = spec["note"]
    assert tool["name"] == name and schema["type"] == "object"
    assert field not in schema["required"] == spec["required"]
    assert schema["properties"][field]["description"] == spec["description"]
    assert spec["fields"][field] == "string"
    assert list(spec["fields"].items()) == [(k,v["type"]) for k,v in schema["properties"].items()]
    print(path.name, name, field)
