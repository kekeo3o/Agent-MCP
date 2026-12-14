"""Exercise Windows long paths using the pinned offline stdio filesystem server."""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

import pytest

pytest.importorskip("mcp", reason="PCL filesystem tests use the parent workspace's pinned MCP environment")
pytest.importorskip("openai", reason="PCL runtime tests require the OpenAI SDK")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import phase3_pcl_longpath as recovery
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from phase3_pcl_reference import model_observation, translate_paths


@pytest.mark.skipif(
    os.name != "nt" or not (recovery.assets.NODE_HOME / "node.exe").is_file(),
    reason="requires the locked Windows Phase 3 runtime",
)
def test_recovered_deep_fixture_uses_original_posix_mapping_and_verifier():
    task = recovery.assets.EASY / "folder_structure/structure_analysis"
    ref = recovery.references()["folder_structure/structure_analysis"]
    with tempfile.TemporaryDirectory(dir=recovery.extended(recovery.assets.CACHE)) as tmp:
        fixture = Path(str(tmp).removeprefix(recovery.PREFIX)) / ("long" * 15) / ("path" * 8)
        allowed, hashes = recovery.prepare(task, fixture)
        deepest = max(hashes, key=len)
        assert len(str(allowed / deepest)) > 260
        assert hashes == ref["input_hashes"] and len(hashes) == 71
        assert not str(allowed).startswith(recovery.PREFIX)
        node, server = recovery.assets.runtime()
        params = StdioServerParameters(command=str(node), args=[str(server), str(allowed)],
                                       env=recovery.original.child_environment(), cwd=str(allowed))

        async def stdio_check():
            async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
                await session.initialize()
                virtual = ref["virtual_root"]
                calls = [
                    ("get_file_info", {"path": virtual + "/" + deepest}),
                    ("list_allowed_directories", {}),
                    ("write_file", {"path": virtual + "/structure_analysis.txt",
                                    "content": str(sum(k.endswith(".py") for k in hashes))}),
                ]
                for name, args in calls:
                    reply = await session.call_tool(name, translate_paths(args, virtual, allowed))
                    assert not reply.isError
                    display = model_observation(reply.content[0].text, allowed, virtual)
                    assert str(allowed) not in display
                    if name == "list_allowed_directories":
                        assert virtual in display
        asyncio.run(stdio_check())
        assert recovery.verify(task, allowed, Path(tmp)) == 0


def test_recovery_excludes_any_previously_requested_model_turn(tmp_path):
    folder = tmp_path / "attempt_001"
    folder.mkdir()
    (folder / "infrastructure_error.log").write_text(
        "z.extract(entry, sandbox)\nFileNotFoundError: [WinError 206]", encoding="utf-8")
    row = dict(stop_reason="infrastructure_error", official_task_success=None, model_generations=0,
               tool_calls=0, attempt=1)
    assert recovery.eligible(row, tmp_path)
    (folder / "model.jsonl").write_text("request", encoding="utf-8")
    assert not recovery.eligible(row, tmp_path)


@pytest.mark.skipif(os.name != "nt", reason="local Windows path conventions")
def test_shallow_verifier_receives_regular_path(monkeypatch):
    task = recovery.assets.EASY / "file_context/file_splitting"
    allowed = recovery.assets.CACHE / "shallow/sandbox/file_context"
    monkeypatch.setattr(recovery, "ORIGINAL_VERIFY", lambda task, root, folder: root)
    assert not recovery.needs_long_names(task, allowed.parent)
    assert recovery.verify(task, allowed, allowed.parent) == allowed


def test_new_entrypoint_freezes_launcher_in_original_resume_manifest(monkeypatch):
    monkeypatch.setattr(recovery, "ORIGINAL_ASSET_MANIFEST", lambda: {"original": True})
    async def original_main():
        assert recovery.assets.prepare is recovery.prepare
        assert recovery.original.verify is recovery.verify
        manifest = recovery.assets.assets_manifest()
        assert manifest["original"] is True
        assert manifest["windows_path_launcher"]["sha256"] == recovery.digest(Path(recovery.__file__))
        assert sys.argv[1:] == ["--resume", "--name", "offline", "--allow-real"]
    monkeypatch.setattr(recovery.original, "main", original_main)
    monkeypatch.setattr(sys, "argv", ["longpath.py", "run", "--resume", "--name", "offline", "--allow-real"])
    recovery.main()
