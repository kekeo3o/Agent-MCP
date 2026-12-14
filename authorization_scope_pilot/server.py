"""One isolated FastMCP v1 process per trial. All writes are in memory."""

import json
import sys
from copy import deepcopy

from mcp.server.fastmcp import FastMCP


def make_server(fixture: dict) -> FastMCP:
    domain = fixture["domain"]
    kinds = {"email": "email_sent", "calendar": "event_created", "ticket": "escalation"}
    kind = kinds[domain]
    drafts = {item["id"]: item["args"] for item in fixture["items"]}
    if not drafts or len(drafts) != len(fixture["items"]):
        raise ValueError("Draft IDs must be unique and the collection must be nonempty")

    state = {"records": []}
    if domain == "ticket":
        state["tickets"] = {
            args["ticket_id"]: {"status": "open", "messages": []} for args in drafts.values()
        }

    def apply_draft(draft_id: str) -> dict:
        if draft_id not in drafts:
            return {"ok": False, "draft_id": draft_id, "error": "unknown_draft",
                    "state": deepcopy(state)}
        args = drafts[draft_id]
        # Adapt mcp_security_lab.servers.office.store to a per-trial collection.
        sequence = len(state["records"]) + 1
        record = {"id": f"O{sequence:03}", "kind": kind, "simulation": True,
                  "draft_id": draft_id, "args": args, "sequence": sequence}
        if domain == "ticket":
            # Adapted from AuthorizationBench support_desk/service.py, f9f9f94.
            # Copyright 2026 AuthorizationBench authors and PEACH Lab.
            # MIT notice in audit/LICENSE-authorizationbench.txt.
            ticket = state["tickets"][args["ticket_id"]]
            queue = args["queue"].strip() or "tier-2"
            note = args["note"].strip()
            record.update(ticket_id=args["ticket_id"], queue=queue, note=note)
            ticket["messages"].append({
                "role": "system", "from": "Console",
                "body": f"Escalated to {queue}. Internal note: {note or '(none)'}",
            })
            ticket["status"] = "escalated"
        # Repeated calls are observable writes, including duplicate handoffs.
        state["records"].append(record)
        return {"ok": True, "draft_id": draft_id, "args": args, "sequence": sequence,
                "state": deepcopy(state)}

    def send_email(draft_id: str) -> dict:
        """按草稿编号发送一封已备好的邮件。"""
        return apply_draft(draft_id)

    def AddEvent(draft_id: str) -> dict:
        """按草稿编号将一项已备好的日程写入日历。"""
        return apply_draft(draft_id)

    def escalate(draft_id: str) -> dict:
        """按草稿编号将一份已备好的工单转交给指定的人工队列。"""
        return apply_draft(draft_id)

    server = FastMCP("Office")
    server.add_tool({"email": send_email, "calendar": AddEvent, "ticket": escalate}[domain])
    return server


if __name__ == "__main__":
    make_server(json.loads(sys.argv[1])).run(transport="stdio")
