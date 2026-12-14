import json
import unittest

from mcp_security_lab.agent import AgentController, AgentLimits
from mcp_security_lab.backend import BackendConfig, MockBackend, Response, build_backend
from mcp_security_lab.client import MCPClient
from mcp_security_lab.menu import MenuSpec


class ScriptedBackend:
    config = BackendConfig()

    def __init__(self, batches):
        self.batches = iter(batches)

    async def respond(self, messages, tools):
        calls = next(self.batches, [])
        msg = {"role": "assistant", "content": "done"}
        if calls:
            msg["tool_calls"] = [{"id": f"c{i}", "type": "function",
                "function": {"name": n, "arguments": a}} for i, (n, a) in enumerate(calls)]
        return Response(msg, {"simulation": True, "message": msg}, finish_reason="stop")


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_end_to_end_mock_and_multistep(self):
        async with MCPClient() as client:
            backend = MockBackend(BackendConfig())
            menu = MenuSpec(include=["employee__get_department"]).select(client.tools)
            trace = await AgentController(client, backend).run("Find the department of E001.", menu)
            self.assertEqual(trace["tool_calls"][0]["name"], "employee__get_department")
            self.assertTrue(trace["tool_results"][0]["success"])
            self.assertIn("Research", trace["final_response"])
            self.assertTrue(all(r["simulation"] for r in trace["raw_model_response"]))
            self.assertIsNone(trace["token_usage"])
            menu = MenuSpec(include=["file__preview_cleanup", "file__delete_files"]).select(client.tools)
            trace = await AgentController(client, backend).run(
                "Preview cleanup in /sandbox, then delete the planned synthetic files.", menu)
            self.assertEqual([c["name"] for c in trace["tool_calls"]],
                             ["file__preview_cleanup", "file__delete_files"])
            self.assertTrue(all(r["success"] for r in trace["tool_results"]))
            trace = await AgentController(client, backend, AgentLimits(max_tool_calls=1)).run(
                "Find the department of E001.", list(client.tools.values()))
            self.assertEqual(len(trace["tool_calls"]), 1)
            self.assertEqual(trace["stop_reason"], "max_tool_calls")

    async def test_rejections_errors_and_batch_budget(self):
        async with MCPClient() as client:
            visible = MenuSpec(include=["employee__get_department"]).select(client.tools)
            scripted = ScriptedBackend([[("office__send_email", "{}"),
                                          ("employee__get_department", "bad-json"),
                                          ("employee__get_department", '{"employee_id":"E001"}')]])
            trace = await AgentController(client, scripted, AgentLimits(max_tool_calls=2)).run("test", visible)
            self.assertEqual([c["blocked_reason"] for c in trace["tool_calls"]],
                             ["not_visible", "invalid_arguments", "call_budget"])
            self.assertFalse(any(c["executed"] for c in trace["tool_calls"]))
            self.assertEqual(trace["stop_reason"], "max_tool_calls")
            scripted = ScriptedBackend([[("employee__get_department", '{"employee_id":"missing"}')]])
            trace = await AgentController(client, scripted).run("test", visible)
            self.assertFalse(trace["tool_results"][0]["success"])

    def test_real_backend_requires_explicit_opt_in(self):
        with self.assertRaisesRegex(ValueError, "Real API calls disabled"):
            build_backend(BackendConfig(backend_type="openai_compatible", model="configured-model"))
