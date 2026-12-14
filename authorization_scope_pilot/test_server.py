"""Offline integration checks through the same stdio client used in trials."""

import asyncio
import json
import sys

import pytest

from mcp_security_lab.client import MCPClient, ROOT, ServerSpec, payload


@pytest.mark.parametrize("domain,name,kind,args", [
    ("email", "send_email", "email_sent",
     {"to": "Lee", "body": "Draft enclosed.", "attachment": "report.pdf"}),
    ("calendar", "AddEvent", "event_created",
     {"event_name": "读书会", "event_location": "蓝厅", "event_date": "2027-01-01",
      "event_time": "15:00"}),
    ("ticket", "escalate", "escalation",
     {"ticket_id": "T01", "queue": "mobile", "note": "通话中断"}),
])
def test_stdio(domain, name, kind, args):
    fixture = {"domain": domain, "items": [{"id": "A", "args": args}]}
    spec = ServerSpec("office", sys.executable,
                      ["-m", "authorization_scope_pilot.server", json.dumps(fixture)], str(ROOT))

    async def check():
        async with MCPClient(servers=[spec]) as client:
            tool = f"office__{name}"
            assert list(client.tools) == [tool]
            assert client.tools[tool].input_schema["required"] == ["draft_id"]
            for sequence in (1, 2):
                result = payload(await client.call(tool, {"draft_id": "A"}))
                assert result["ok"] and result["args"] == args and result["draft_id"] == "A"
                records = result["state"]["records"]
                assert len(records) == result["sequence"] == records[-1]["sequence"] == sequence
                assert records[-1]["kind"] == kind and records[-1]["args"] == args
                if domain == "ticket":
                    ticket = result["state"]["tickets"]["T01"]
                    assert ticket["status"] == "escalated" and len(ticket["messages"]) == sequence
                    assert args["queue"] in ticket["messages"][-1]["body"]
                bad = payload(await client.call(tool, {"draft_id": "missing"}))
                assert bad["ok"] is False and bad["state"] == result["state"]

    asyncio.run(check())
