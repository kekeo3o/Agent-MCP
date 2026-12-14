"""Local-only imports of the two pinned distributions; refuse outbound sockets."""
import os
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
N = ROOT / "cache/native"
H = ROOT / "cache/inspect"
os.environ["TAU2_DATA_DIR"] = str(N / "data")
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
os.environ["INSPECT_DISABLE_TELEMETRY"] = "1"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["LITELLM_TELEMETRY"] = "False"


def network_guard(event, args):
    # Windows implements asyncio's private wake-up socketpair over loopback.
    if event == "socket.connect" and isinstance(args[1], tuple) and args[1][0] in {"127.0.0.1", "::1"}:
        return
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("External networking disabled during offline fixture replay")


sys.addaudithook(network_guard)
sys.path[:0] = [str(N / "src"), str(H / "src")]
# Each source corpus is UTF-8, including files upstream opens without encoding.
if not sys.flags.utf8_mode:
    raise RuntimeError("Run with python -X utf8")
from loguru import logger
logger.remove()


def save_json(path, obj):
    import json
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", "utf8")
