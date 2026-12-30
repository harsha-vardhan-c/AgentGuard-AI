"""Real MCP server (Streamable HTTP). Internal capability is never exposed to the model."""

from hmac import compare_digest
from mcp.server.fastmcp import FastMCP
from . import config
from .store import Store

mcp = FastMCP(
    "AgentGuard IT Operations",
    host=config.MCP_HOST,
    port=config.MCP_PORT,
    stateless_http=True,
    json_response=True,
)


def run(name, request_id, capability, **args):
    if not config.MCP_TOKEN or not compare_digest(
        capability.encode(), config.MCP_TOKEN.encode()
    ):
        return {"status": "denied", "message": "Invalid internal capability."}
    return Store().execute(request_id, name, args)


@mcp.tool()
def get_employee(request_id: str, capability: str, employee_id: str) -> dict:
    """Look up a synthetic staff directory record by employee ID (E001–E004)."""
    return run("get_employee", request_id, capability, employee_id=employee_id)


@mcp.tool()
def create_ticket(
    request_id: str,
    capability: str,
    title: str,
    description: str,
    priority: str = "normal",
) -> dict:
    """Create a support ticket for the current employee. Priority: low, normal, or high."""
    return run(
        "create_ticket",
        request_id,
        capability,
        title=title,
        description=description,
        priority=priority,
    )


@mcp.tool()
def get_ticket_status(request_id: str, capability: str, ticket_id: str) -> dict:
    """Check a specific ticket belonging to the current employee."""
    return run("get_ticket_status", request_id, capability, ticket_id=ticket_id)


@mcp.tool()
def search_tickets(request_id: str, capability: str) -> dict:
    """List the current employee's support tickets."""
    return run("search_tickets", request_id, capability)


@mcp.tool()
def list_catalog(request_id: str, capability: str) -> dict:
    """List supported software and repository access options."""
    return run("list_catalog", request_id, capability)


@mcp.tool()
def grant_software_access(
    request_id: str, capability: str, resource: str, level: str, reason: str
) -> dict:
    """Request an access grant for the current employee. Only approved catalog permissions are supported."""
    return run(
        "grant_software_access",
        request_id,
        capability,
        resource=resource,
        level=level,
        reason=reason,
    )


@mcp.tool()
def revoke_software_access(
    request_id: str, capability: str, resource: str, level: str, reason: str
) -> dict:
    """Request removal of the current employee's existing access."""
    return run(
        "revoke_software_access",
        request_id,
        capability,
        resource=resource,
        level=level,
        reason=reason,
    )


if __name__ == "__main__":
    Store()
    mcp.run(transport="streamable-http")
