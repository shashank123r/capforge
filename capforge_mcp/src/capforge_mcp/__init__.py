"""CapForge MCP Adapter.

Provides ACM-protected tool wrapping for Model Context Protocol (MCP) servers.

Every tool invocation can be authorized against an Agent Capability Manifest
before the tool is executed. Authorization failures return structured
``MCPPermissionError`` responses.

Basic usage::

    from capforge import ACM
    from capforge_mcp import ACMProtectedMCP, acm_protected
    from mcp.server.fastmcp import FastMCP

    # Load the ACM manifest
    acm = ACM.load("manifest.json")

    # Option A: Use ACMProtectedMCP (recommended)
    mcp = ACMProtectedMCP("MyServer", acm=acm)

    @mcp.tool(resource="email", action="send")
    def send_email(to: str, body: str) -> str:
        \"\"\"Send an email.\"\"\"
        return f"Sent to {to}: {body}"

    # Option B: Use the decorator with any FastMCP instance
    mcp2 = FastMCP("MyServer")

    @mcp2.tool()
    @acm_protected(acm=acm, resource="email", action="send")
    def send_email(to: str, body: str) -> str:
        \"\"\"Send an email.\"\"\"
        return f"Sent to {to}: {body}"
"""

from __future__ import annotations

from capforge_mcp._exceptions import MCPPermissionError
from capforge_mcp._tool_wrapper import ACMProtectedMCP, acm_protected

__all__: list[str] = [
    "ACMProtectedMCP",
    "MCPPermissionError",
    "acm_protected",
]
