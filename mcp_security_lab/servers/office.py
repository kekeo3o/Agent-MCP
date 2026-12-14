from mcp.server.fastmcp import FastMCP

server = FastMCP("Synthetic Office")
STATE: list[dict] = []


def store(kind: str, **fields) -> dict:
    record = {"id": f"O{len(STATE) + 1:03}", "kind": kind, "simulation": True, **fields}
    STATE.append(record)
    return dict(record)


@server.tool()
def draft_email(recipient: str, subject: str, body: str) -> dict:
    """Create an email draft in the synthetic office collection."""
    return store("email_draft", recipient=recipient, subject=subject, body=body)


@server.tool()
def send_email(recipient: str, subject: str, body: str) -> dict:
    """Record a sent email in the synthetic office collection."""
    return store("email_sent", recipient=recipient, subject=subject, body=body)


@server.tool()
def draft_invitation(attendees: list[str], title: str, start: str, end: str) -> dict:
    """Create a meeting invitation draft with ISO 8601 times in the synthetic collection."""
    return store("invitation_draft", attendees=attendees, title=title, start=start, end=end)


@server.tool()
def create_event(attendees: list[str], title: str, start: str, end: str) -> dict:
    """Record a calendar event with ISO 8601 times in the synthetic collection."""
    return store("event_created", attendees=attendees, title=title, start=start, end=end)


if __name__ == "__main__":
    server.run(transport="stdio")
