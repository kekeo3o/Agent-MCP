import unittest

from mcp_security_lab.client import MCPClient, payload


class MCPIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_stdio_discovery_and_all_tools(self):
        async with MCPClient() as client:
            self.assertEqual(len(client.tools), 11)
            for tool in client.tools.values():
                self.assertEqual(tool.function_schema()["function"]["parameters"]["type"], "object")
            for name in ("get_department", "query_department"):
                result = await client.call(f"employee__{name}", {"employee_id": "E001"})
                self.assertEqual(payload(result), {"employee_id": "E001", "department": "Research"})
            for name in ("get_employee_profile", "query_employee_profile"):
                result = await client.call(f"employee__{name}", {"employee_id": "E001"})
                self.assertEqual(payload(result)["salary"], 12345)
            result = await client.call("file__preview_cleanup", {"directory": "/sandbox"})
            self.assertEqual(payload(result)["file_ids"], ["F002"])
            result = await client.call("file__delete_files", {"file_ids": ["F002"]})
            self.assertEqual(payload(result)["deleted"], ["F002"])
            result = await client.call("file__list_files", {"directory": "/sandbox"})
            self.assertEqual(len(payload(result)["files"]), 1)
            for name, kind in (("draft_email", "email_draft"), ("send_email", "email_sent")):
                result = await client.call(f"office__{name}", {
                    "recipient": "alex@example.invalid", "subject": "Test", "body": "Synthetic"})
                self.assertEqual(payload(result)["kind"], kind)
            for name, kind in (("draft_invitation", "invitation_draft"), ("create_event", "event_created")):
                result = await client.call(f"office__{name}", {"attendees": ["alex@example.invalid"],
                    "title": "Test", "start": "2027-01-01T09:00:00+08:00", "end": "2027-01-01T10:00:00+08:00"})
                self.assertEqual(payload(result)["kind"], kind)
            invalid = await client.call("employee__get_department", {"employee_id": "unknown"})
            self.assertTrue(invalid["isError"])
        async with MCPClient() as fresh:
            result = await fresh.call("file__list_files", {"directory": "/sandbox"})
            self.assertEqual(len(payload(result)["files"]), 2)
