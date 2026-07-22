"""CapForge x FastAPI - ACM-protected API endpoints example.

Demonstrates protecting FastAPI endpoints with ACM authorization checks.

Prerequisites:
    pip install capforge fastapi uvicorn

Usage:
    python examples/fastapi/acm_protected_api.py

Then test with curl:
    curl http://localhost:8000/agents/support-bot
    curl -X POST http://localhost:8000/agents/support-bot/execute \
         -H "X-ACM-Token: $(cat /tmp/acm.json | base64 -w0)" \
         -H "Content-Type: application/json" \
         -d '{"action": "search_kb", "params": {"query": "ACM protocol"}}'
"""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from typing import Annotated, Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, status

from capforge import ACM, Capability
from capforge._crypto import generate_private_key

# -- Bootstrap: create a signed ACM for testing ---------------------

KEY = generate_private_key()

MANIFEST = ACM.create(
    spiffe_id="spiffe://acme-corp.com/agent/support-bot",
    sponsor="alice@acme-corp.com",
    capabilities=[
        Capability(resource="agent", action="read"),
        Capability(resource="agent", action="execute"),
        Capability(resource="knowledge_base", action="read"),
    ],
    ttl=3600,
)
MANIFEST.sign(KEY)

# Save for curl testing
acm_path = Path("/tmp/acm.json")
acm_path.write_text(MANIFEST.to_json())
print(f"Info: ACM saved to {acm_path} (for curl testing)")

# -- FastAPI app ----------------------------------------------------

app = FastAPI(
    title="CapForge x FastAPI",
    description=(
        "ACM-protected API endpoints - agents declare their "
        "authorized capabilities via signed manifests."
    ),
    version="0.1.0",
)


# -- ACM dependencies -----------------------------------------------


async def get_acm_from_header(
    x_acm_token: Annotated[str | None, Header()] = None,
) -> ACM | None:
    """Extract and verify an ACM document from the X-ACM-Token header.

    The token is a base64-encoded ACM JSON document.

    Parameters
    ----------
    x_acm_token:
        The base64-encoded ACM document.

    Returns
    -------
    ACM | None
        The decoded ACM, or None if no token is provided.

    Raises
    ------
    HTTPException
        If the token is invalid or the ACM is structurally invalid.
    """
    if x_acm_token is None:
        return None
    try:
        decoded = base64.b64decode(x_acm_token).decode("utf-8")
        acm_data: dict[str, Any] = json.loads(decoded)
        return ACM.load(acm_data)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid ACM token: {exc}",
        ) from exc


async def require_acm(
    acm: Annotated[ACM | None, Depends(get_acm_from_header)],
) -> ACM:
    """Require a valid ACM document.

    Parameters
    ----------
    acm:
        The ACM from the header dependency.

    Returns
    -------
    ACM
        The verified ACM document.

    Raises
    ------
    HTTPException
        If no ACM is provided.
    """
    if acm is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-ACM-Token header is required",
        )
    return acm


def require_capability(resource: str, action: str) -> Any:
    """Create a dependency that checks a specific capability.

    Parameters
    ----------
    resource:
        The resource to check.
    action:
        The action to check.

    Returns
    -------
    Callable
        A FastAPI dependency that checks the capability.
    """

    async def _check(
        acm: Annotated[ACM, Depends(require_acm)],
    ) -> ACM:
        result = acm.check(resource=resource, action=action)
        if not result.allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"ACM denied: {result.reason}",
            )
        return acm

    return _check


# -- Routes ---------------------------------------------------------


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint - no ACM required."""
    return {
        "message": "CapForge x FastAPI - ACM-protected API",
        "docs": "/docs",
        "example_acm_path": str(acm_path),
    }


@app.get("/agents/{agent_id}")
async def get_agent(
    agent_id: str,
    acm: Annotated[ACM, Depends(require_capability("agent", "read"))],
) -> dict[str, str]:
    """Get agent information - requires agent:read capability."""
    return {
        "agent_id": agent_id,
        "status": "active",
        "authorized_by": acm.issuer or acm.sponsor,
        "capabilities": [f"{c.resource}:{c.action}" for c in acm.capabilities_list],
    }


@app.post("/agents/{agent_id}/execute")
async def execute_agent_action(
    agent_id: str,
    body: dict[str, Any],
    acm: Annotated[ACM, Depends(require_capability("agent", "execute"))],
) -> dict[str, str]:
    """Execute an agent action - requires agent:execute capability.

    The request body should contain:
    - action: the action name (e.g., search_kb)
    - params: dict of parameters
    """
    action = body.get("action", "unknown")
    params = body.get("params", {})

    # Map actions to resource/action for tool-level check
    action_map: dict[str, tuple[str, str]] = {
        "search_kb": ("knowledge_base", "read"),
        "search_email": ("email", "read"),
        "send_email": ("email", "send"),
        "delete_user": ("user_management", "delete"),
    }

    act_resource, act_action = action_map.get(action, (action, "execute"))

    tool_result = acm.check(
        resource=act_resource,
        action=act_action,
        tool=action,
    )

    if not tool_result.allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"ACM denied: {tool_result.reason}",
        )

    # Simulate execution
    result = f"Executed {action} with params: {params}"
    return {
        "status": "executed",
        "agent_id": agent_id,
        "action": action,
        "result": result,
    }


# -- Entry point ----------------------------------------------------


def main() -> None:
    """Run the FastAPI server."""
    print("=" * 70)
    print("CapForge x FastAPI - ACM-Protected API Example")
    print("=" * 70)

    print(f"\nKey ACM for testing saved to: {acm_path}")
    print(f"   Agent: {MANIFEST.spiffe_id}")
    caps_str = [f"{c.resource}:{c.action}" for c in MANIFEST.capabilities_list]
    print(f"   Capabilities: {caps_str}")

    print("\nStarting server at http://localhost:8000")
    print("   API docs at http://localhost:8000/docs")
    print()
    print("   Test commands:")
    print("     # Get ACM token (base64):")
    print(f"     ACM_B64=$(cat {acm_path} | base64 -w0)")
    print()
    print("     # Authorized request:")
    print("     curl -X POST http://localhost:8000/agents/support-bot/execute \\")
    print('       -H "X-ACM-Token: $ACM_B64" \\')
    print('       -H "Content-Type: application/json" \\')
    print('       -d \'{"action": "search_kb", "params": {"query": "ACM"}}\'')
    print()
    print("     # Unauthorized request (no token):")
    print("     curl http://localhost:8000/agents/support-bot")
    print()
    print("-" * 70)

    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")


if __name__ == "__main__":
    main()
