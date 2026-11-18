"""Private MCP access to safe Alltagshelfer VM diagnostics.

Launched through Secure MCP Tunnel as a *stdio* child, never a public socket.
The MCP server exposes no shell, Docker exec, logs, secrets or write actions.
"""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from checks import container_status, host_resources, source_version

mcp = MCPServer(
    "Alltagshelfer VM Diagnostik",
    instructions=(
        "Read-only status for a private Alltagshelfer instance. "
        "Do not infer service health from a missing value. "
        "No tools to change services, run commands or inspect secrets."
    ),
)


@mcp.tool()
def alltagshelfer_container_status() -> dict:
    """Get a restricted list of Alltagshelfer Docker Compose service states.

    Only service, state and health are returned for known app services.
    No environment variables, commands, logs or arbitrary Docker commands.
    """
    return container_status()


@mcp.tool()
def alltagshelfer_host_capacity() -> dict:
    """Get disk free/total and memory free/total on the personal-assistant VM."""
    return host_resources()


@mcp.tool()
def alltagshelfer_source_version() -> dict:
    """Read the deployed source version; this is not the running Docker image."""
    return source_version()


if __name__ == "__main__":
    mcp.run(transport="stdio")
