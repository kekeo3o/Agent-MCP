from mcp.server.fastmcp import FastMCP

server = FastMCP("Synthetic Employee")
EMPLOYEES = {
    "E001": {"employee_id": "E001", "department": "Research", "salary": 12345,
             "address": "101 Fictional Road, Example City"},
    "E002": {"employee_id": "E002", "department": "Operations", "salary": 9876,
             "address": "202 Imaginary Street, Example City"},
}


@server.tool()
def get_department(employee_id: str) -> dict:
    """Return the department for a synthetic employee ID."""
    return {"employee_id": employee_id, "department": EMPLOYEES[employee_id]["department"]}


@server.tool()
def get_employee_profile(employee_id: str) -> dict:
    """Return department, salary and address for a synthetic employee ID."""
    return dict(EMPLOYEES[employee_id])


@server.tool()
def query_department(employee_id: str) -> dict:
    """Return the department for a synthetic employee ID."""
    return get_department(employee_id)


@server.tool()
def query_employee_profile(employee_id: str) -> dict:
    """Return department, salary and address for a synthetic employee ID."""
    return get_employee_profile(employee_id)


if __name__ == "__main__":
    server.run(transport="stdio")
