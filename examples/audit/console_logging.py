#!/usr/bin/env python3
"""Console audit logging example.

Demonstrates how to log authorization decisions to the console
using CapForge's audit logger.

Usage:
    python examples/audit/console_logging.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from capforge import ACM, Capability, Constraints
from capforge_audit import AuditLogger, console_handler

# ── Setup ─────────────────────────────────────────────────────────

acm = ACM.create(
    spiffe_id="spiffe://acme.org/agent/bot",
    sponsor="dev@acme.org",
    capabilities=[
        Capability(resource="email", action="send"),
        Capability(resource="database", action="read"),
    ],
    constraints=Constraints(max_cost_per_session=0.50),
    ttl=3600,
)

logger = AuditLogger(handlers=[console_handler])

# ── Scenario 1: Authorized ───────────────────────────────────────

print("\n┌─ Scenario 1: Authorized request ─────────────────┐\n")

result = acm.check(
    resource="email",
    action="send",
    logger=logger,
)
print(f"  Decision: {'✅ ALLOWED' if result.allowed else '❌ DENIED'}")

# ── Scenario 2: Unauthorized ─────────────────────────────────────

print("\n┌─ Scenario 2: Unauthorized request ───────────────┐\n")

result = acm.check(
    resource="admin",
    action="shutdown",
    logger=logger,
)
print(f"  Decision: {'✅ ALLOWED' if result.allowed else '❌ DENIED'}")

# ── Scenario 3: Budget exceeded ─────────────────────────────────

print("\n┌─ Scenario 3: Budget exceeded ─────────────────────┐\n")

result = acm.check(
    resource="email",
    action="send",
    cost=1.00,  # exceeds 0.50 budget
    logger=logger,
)
print(f"  Decision: {'✅ ALLOWED' if result.allowed else '❌ DENIED'}")

# ── Scenario 4: Blocked tool ────────────────────────────────────

print("\n┌─ Scenario 4: Blocked tool ────────────────────────┐\n")

acm_with_tool_block = ACM.create(
    spiffe_id="spiffe://acme.org/agent/bot",
    sponsor="dev@acme.org",
    capabilities=[Capability(resource="email", action="send")],
    constraints=Constraints(disallowed_tools=["send_spam"]),
    ttl=3600,
)

result = acm_with_tool_block.check(
    resource="email",
    action="send",
    tool="send_spam",
    logger=logger,
)
print(f"  Decision: {'✅ ALLOWED' if result.allowed else '❌ DENIED'}")

print("\n" + "=" * 52)
print("All audit events logged to console above.")
print("=" * 52)
