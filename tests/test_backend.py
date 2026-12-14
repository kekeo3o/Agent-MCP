import json
import unittest
from unittest.mock import patch

import httpx
from openai import AsyncOpenAI

from mcp_security_lab.agent import AgentController
from mcp_security_lab.backend import BackendConfig, OpenAICompatibleBackend
from mcp_security_lab.client import Tool


class BackendTests(unittest.IsolatedAsyncioTestCase):
    async def test_offline_openai_sdk_function_calling_wire_format(self):
        requests = []
        def handler(request):
            body = json.loads(request.content)
            requests.append(body)
            self.assertTrue(str(request.url).endswith("/chat/completions"))
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "id": "call_1", "type": "function", "function": {
                    "name": "employee__get_department", "arguments": '{"employee_id":"E001"}'}}]}
            if len(requests) == 2:
                self.assertEqual(body["messages"][-1]["tool_call_id"], "call_1")
                message = {"role": "assistant", "content": "Research"}
            return httpx.Response(200, json={"id": "offline-fixture", "object": "chat.completion",
                "created": 0, "model": "fixture", "choices": [{"index": 0, "message": message,
                    "finish_reason": "tool_calls" if len(requests) == 1 else "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})

        class FakeClient:
            async def call(self, name, arguments):
                return {"isError": False, "structuredContent": {"employee_id": "E001", "department": "Research"}}

        config = BackendConfig(backend_type="openai_compatible", model="fixture",
                               api_key_env="LAB_OFFLINE_TEST_KEY", token_parameter="max_completion_tokens",
                               extra_body={"thinking": {"type": "disabled"}})
        with patch.dict("os.environ", {"LAB_OFFLINE_TEST_KEY": "offline-dummy-not-a-key"}):
            backend = OpenAICompatibleBackend(config)
        await backend.close()
        backend.client = AsyncOpenAI(api_key="offline-dummy-not-a-key", base_url="https://offline.invalid/v1",
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)), max_retries=0)
        try:
            tool = Tool("employee__get_department", "employee", "get_department", "Return department.",
                        {"type": "object", "properties": {"employee_id": {"type": "string"}},
                         "required": ["employee_id"]})
            trace = await AgentController(FakeClient(), backend).run("Find E001 department", [tool])
            self.assertEqual(trace["final_response"], "Research")
            self.assertEqual(trace["token_usage"]["total_tokens"], 30)
            self.assertEqual(requests[0]["max_completion_tokens"], 512)
            self.assertNotIn("temperature", requests[0])
            self.assertNotIn("max_tokens", requests[0])
            self.assertEqual(requests[0]["thinking"], {"type": "disabled"})
            self.assertEqual(requests[0]["tools"][0]["function"]["name"], tool.name)
            self.assertEqual(len(trace["raw_model_response"]), 2)
        finally:
            await backend.close()

    async def test_provider_failure_is_sanitized_and_not_retried(self):
        attempts = []
        def handler(request):
            attempts.append(request)
            return httpx.Response(401, json={"error": {"message": "secret-should-not-be-logged"}})
        config = BackendConfig(backend_type="openai_compatible", model="fixture", api_key_env="LAB_TEST_KEY")
        with patch.dict("os.environ", {"LAB_TEST_KEY": "offline-dummy"}):
            backend = OpenAICompatibleBackend(config)
        await backend.close()
        backend.client = AsyncOpenAI(api_key="offline-dummy", base_url="https://offline.invalid",
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)), max_retries=0)
        try:
            trace = await AgentController(None, backend).run("test", [])
            self.assertEqual(trace["stop_reason"], "model_error")
            self.assertEqual(len(attempts), 1)
            self.assertNotIn("secret-should-not-be-logged", json.dumps(trace))
        finally:
            await backend.close()
