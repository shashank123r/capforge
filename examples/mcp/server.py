#!/usr/bin/env python3
"""MCP server with ACM-protected tools.

This example demonstrates how the CapForge MCP adapter protects tool
execution using an Agent Capability Manifest (ACM).

Every tool invocation passes through ``ACM.check()`` before the
tool is executed. Unauthorized attempts are rejected with a
structured ``MCPPermissionError``.

Usage
-----
    # 1. Start the server
    uv run examples/mcp/server.py

    # 2. Test with the MCP Inspector (in another terminal)
    npx @modelcontextprotocol/inspector

    # 3. Or run the demo script
    bash examples/mcp/demo.sh
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING

from capforge import ACM, Capability, Constraints
from capforge._crypto import generate_private_key

if TYPE_CHECKING:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

# Add project root to path so we can import capforge_mcp
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from capforge_mcp import ACMProtectedMCP

# ── ACM Manifest Setup ──────────────────────────────────────────
# We create an ACM manifest that authorizes specific capabilities.
# In production, this would be loaded from a signed file.

MANIFEST_PATH = Path(__file__).parent / "manifest.json"


def _get_key() -> Ed25519PrivateKey:
    """Generate an ephemeral Ed25519 key for signing."""
    return generate_private_key()


def load_or_create_acm() -> ACM:
    """Load an existing ACM or create a new one for this demo."""
    if MANIFEST_PATH.exists():
        acm = ACM.load(MANIFEST_PATH)
        # Sign it if unsigned
        if acm.signature is None:
            key = _get_key()
            acm.sign(key)
            acm.save(MANIFEST_PATH)
        return acm

    # Create a fresh ACM
    acm = ACM.create(
        spiffe_id="spiffe://capforge.org/agent/mcp-server",
        sponsor="dev@capforge.org",
        capabilities=[
            Capability(resource="email", action="send"),
            Capability(resource="database", action="read"),
            Capability(resource="database", action="write"),
            Capability(resource="weather", action="read"),
            Capability(resource="user_management", action="delete"),
        ],
        constraints=Constraints(
            max_cost_per_session=0.50,
            max_tokens_per_session=100000,
            max_execution_seconds=30,
            allowed_models=["gpt-4", "gpt-5", "claude-3", "claude-4"],
            disallowed_tools=["send_spam", "delete_everything"],
        ),
        ttl=86400,  # 24 hours
        model="gpt-5",
        provider="openai",
        metadata={"purpose": "MCP integration demo"},
    )

    # Sign with an ephemeral key for the demo
    key = _get_key()
    acm.sign(key)
    acm.save(MANIFEST_PATH)
    print(f"[INFO] ACM created and saved to {MANIFEST_PATH}")
    return acm


# ── Server Setup ────────────────────────────────────────────────

acm = load_or_create_acm()
mcp = ACMProtectedMCP("CapForge Demo Server", acm=acm)


# ── Tools ───────────────────────────────────────────────────────


@mcp.tool(resource="email", action="send")
def send_email(to: str, body: str) -> str:
    """Send an email to a recipient.

    Requires the 'email:send' capability in the ACM manifest.

    Args:
        to: Email recipient address.
        body: Email body content.

    Returns:
        Confirmation message.
    """
    print(f"[AUTHORIZED] send_email(to={to})")
    return f"Email sent to {to}: {body}"


@mcp.tool(resource="database", action="read")
def query_database(query: str) -> str:
    """Execute a read-only database query.

    Requires the 'database:read' capability in the ACM manifest.

    Args:
        query: SQL query to execute.

    Returns:
        Query result summary.
    """
    print(f"[AUTHORIZED] query_database(query={query!r})")
    return f"Query result: {query}"


@mcp.tool(resource="database", action="write")
def write_database(table: str, data: str) -> str:
    """Write data to the database.

    Requires the 'database:write' capability in the ACM manifest.

    Args:
        table: Target table name.
        data: Data to write (JSON string).

    Returns:
        Confirmation message.
    """
    print(f"[AUTHORIZED] write_database(table={table})")
    return f"Data written to {table}: {data}"


@mcp.tool(resource="weather", action="read")
def get_weather(city: str) -> str:
    """Get the current weather for a city.

    Requires the 'weather:read' capability in the ACM manifest.

    Args:
        city: City name.

    Returns:
        Weather report string.
    """
    print(f"[AUTHORIZED] get_weather(city={city})")
    return f"Weather in {city}: 22°C, partly cloudy"


@mcp.tool(resource="user_management", action="delete")
def delete_user(user_id: str) -> str:
    """Delete a user by ID.

    Requires the 'user_management:delete' capability in the ACM
    manifest. This is a sensitive operation — the ACM must
    explicitly authorize it.

    Args:
        user_id: User ID to delete.

    Returns:
        Confirmation message.
    """
    print(f"[AUTHORIZED] delete_user(user_id={user_id})")
    return f"User {user_id} deleted"


# ── Unauthorized tool (for demonstration) ───────────────────────
# This tool requires a capability NOT in the manifest.
# Uncomment to test: calling it will raise MCPPermissionError.

# @mcp.tool(resource="admin", action="shutdown")
# def shutdown_server(reason: str) -> str:
#     """Shut down the server. Requires admin:shutdown — NOT authorized."""
#     return f"Server shutting down: {reason}"


# ── Entry Point ─────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("CapForge ACM-Protected MCP Server")
    print("=" * 60)
    print(f"  SPIFFE ID: {acm.spiffe_id}")
    print(f"  Sponsor:   {acm.sponsor}")
    print(f"  Capabilities: {len(acm.capabilities_list)}")
    print(f"  Expires:   {acm.expires_at}")
    print(f"  Signed:    {'yes' if acm.signature else 'no'}")
    print("-" * 60)
    print("  Tools registered:")
    print("    ✓ send_email(to, body)")
    print("    ✓ query_database(query)")
    print("    ✓ write_database(table, data)")
    print("    ✓ get_weather(city)")
    print("    ✓ delete_user(user_id)")
    print("=" * 60)
    print()

    # Start the server on stdio transport
    # Test with: npx @modelcontextprotocol/inspector
    mcp.run(transport="stdio")
