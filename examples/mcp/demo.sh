#!/usr/bin/env bash
# ────────────────────────────────────────────────────────────────
# CapForge MCP Integration — Demo Script
# ────────────────────────────────────────────────────────────────
# This script demonstrates ACM-protected MCP tool invocation
# using a Python client that connects directly to the server.
#
# Usage:
#   bash examples/mcp/demo.sh
#
# Prerequisites:
#   pip install capforge capforge-mcp mcp
# ────────────────────────────────────────────────────────────────

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"

echo "═══════════════════════════════════════════════════════════"
echo "  CapForge × MCP — Authorization Demo"
echo "═══════════════════════════════════════════════════════════"
echo ""

# Step into project root
cd "$PROJECT_DIR"

# Ensure the MCP adapter is installed
echo "[1/5] Ensuring capforge-mcp is installed..."
pip install -e capforge_mcp/ -q 2>&1 | tail -2
echo "  ✓ capforge-mcp ready"
echo ""

# Generate or load the ACM manifest
echo "[2/5] ACM manifest check..."
if [ -f "$SCRIPT_DIR/manifest.json" ]; then
    echo "  ✓ Manifest exists at examples/mcp/manifest.json"
else
    echo "  Creating manifest..."
    # Will be created by the server on first run
fi
echo ""

# Validate the manifest
echo "[3/5] Validating ACM..."
python -c "
from capforge import ACM
acm = ACM.load('$SCRIPT_DIR/manifest.json')
print(f'  Agent:      {acm.spiffe_id}')
print(f'  Sponsor:    {acm.sponsor}')
print(f'  Capabilities: {len(acm.capabilities_list)}')
print(f'  Constraints: cost={acm.constraints_obj.max_cost_per_session} USD')
for c in acm.capabilities_list:
    print(f'    ✓ {c.resource}:{c.action}')
print(f'  Status: {\"valid\" if acm.is_valid() else \"expired\"}')
print(f'  Signed: {\"yes\" if acm.signature else \"no\"}')
" 2>&1
echo ""

# Run the Python demo client
echo "[4/5] Running authorization scenarios..."
echo ""

python3 << 'PYEOF'
"""Client-side demo of ACM-protected MCP tools."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(".").resolve()))

from capforge import ACM
from capforge_mcp import acm_protected, MCPPermissionError

# Load the manifest
acm = ACM.load("examples/mcp/manifest.json")
print("  ┌─ Authorized tool call ──────────────────────────┐")

# This should succeed — email:send is in the manifest
@acm_protected(acm=acm, resource="email", action="send")
def send_email(to: str, body: str) -> str:
    return f"  │ Email sent to {to}: {body}"

try:
    result = send_email(to="user@example.com", body="Hello!")
    print(f"  │ {result}")
    print("  │ ✅ AUTHORIZED")
except MCPPermissionError as e:
    print(f"  │ ❌ DENIED: {e}")

print("  └────────────────────────────────────────────────┘")
print()

# This should fail — admin:shutdown is NOT in the manifest
print("  ┌─ Unauthorized tool call ────────────────────────┐")

@acm_protected(acm=acm, resource="admin", action="shutdown")
def shutdown_server(reason: str) -> str:
    return f"Server shutting down: {reason}"

try:
    shutdown_server(reason="maintenance")
    print("  │ ❌ UNEXPECTED SUCCESS (auth gap!)")
except MCPPermissionError as e:
    print(f"  │ ❌ DENIED: {e}")
    print(f"  │    Constraint: {e.decision.failed_constraint}")
    print("  │ ✅ Authorization correctly enforced")

print("  └────────────────────────────────────────────────┘")
print()

# This should also fail — cost exceeds budget
print("  ┌─ Budget exceeded ───────────────────────────────┐")

@acm_protected(acm=acm, resource="email", action="send", cost=1.00)
def expensive_email(to: str, body: str) -> str:
    return f"Expensive email sent to {to}"

try:
    expensive_email(to="admin@example.com", body="spend all")
    print("  │ ❌ UNEXPECTED SUCCESS (budget gap!)")
except MCPPermissionError as e:
    print(f"  │ ❌ DENIED: {e}")
    print(f"  │    Constraint: {e.decision.failed_constraint}")
    print("  │ ✅ Budget enforcement working")

print("  └────────────────────────────────────────────────┘")
print()

print("  ┌─ Structured error from MCPPermissionError ─────┐")
# Show the structured MCP error format
@acm_protected(acm=acm, resource="admin", action="shutdown")
def test_tool(reason: str) -> str:
    return f"Test: {reason}"

try:
    test_tool(reason="test")
except MCPPermissionError as e:
    mcp_error = e.to_mcp_error
    print(f"  │ Error code:  {mcp_error['code']}")
    print(f"  │ Message:     {mcp_error['message']}")
    print(f"  │ Tool:        {mcp_error['data']['tool']}")
    print(f"  │ Constraint:  {mcp_error['data']['constraint']}")
    print(f"  │ Reason:      {mcp_error['data']['reason']}")

print("  └────────────────────────────────────────────────┘")
PYEOF

echo ""
echo "[5/5] Summary"
echo "───────────────────────────────────────────────────────────"
echo "  ✓ Authorized tool:  passes through ACM.check()"
echo "  ✓ Unauthorized:     raises MCPPermissionError"
echo "  ✓ Budget exceeded:  blocked by ACM constraints"
echo "  ✓ Structured errors: MCP-compatible error format"
echo ""
echo "  Next steps:"
echo "    uv run examples/mcp/server.py"
echo "    # then in another terminal:"
echo "    npx @modelcontextprotocol/inspector"
echo "═══════════════════════════════════════════════════════════"
