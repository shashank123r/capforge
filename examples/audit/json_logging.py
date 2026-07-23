#!/usr/bin/env python3
"""JSON file audit logging example.

Demonstrates how to log authorization decisions as JSON Lines
to a file using CapForge's audit logger.

Usage:
    python examples/audit/json_logging.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from capforge import ACM, Capability, Constraints
from capforge_audit import AuditLogger, json_handler

# ── Setup ─────────────────────────────────────────────────────────

AUDIT_LOG = Path(__file__).parent / "audit_log.jsonl"

acm = ACM.create(
    spiffe_id="spiffe://acme.org/agent/bot",
    sponsor="dev@acme.org",
    capabilities=[
        Capability(resource="email", action="send"),
        Capability(resource="database", action="read"),
    ],
    constraints=Constraints(
        max_cost_per_session=0.50,
        max_tokens_per_session=10000,
    ),
    ttl=3600,
)

logger = AuditLogger(handlers=[json_handler(AUDIT_LOG)])

# ── Scenario 1: Authorized ───────────────────────────────────────

print("┌─ Scenario 1: Authorized request ──────────────────┐")
result = acm.check(resource="email", action="send", logger=logger)
print(f"│ Decision: {'✅ ALLOWED' if result.allowed else '❌ DENIED'}")

# ── Scenario 2: Unauthorized ─────────────────────────────────────

print("├─ Scenario 2: Unauthorized request ────────────────┤")
result = acm.check(resource="admin", action="shutdown", logger=logger)
print(f"│ Decision: {'✅ ALLOWED' if result.allowed else '❌ DENIED'}")

# ── Scenario 3: Near budget ──────────────────────────────────────

print("├─ Scenario 3: Near budget limit ───────────────────┤")
result = acm.check(
    resource="database",
    action="read",
    cost=0.45,
    session_cost=0.45,
    logger=logger,
)
print(f"│ Decision: {'✅ ALLOWED' if result.allowed else '❌ DENIED'}")
print(f"│ Remaining budget: {result.remaining_budget}")

# ── Scenario 4: Budget exceeded ─────────────────────────────────

print("├─ Scenario 4: Budget exceeded ─────────────────────┤")
result = acm.check(
    resource="database",
    action="read",
    cost=0.10,
    session_cost=0.60,  # session total exceeds 0.50
    logger=logger,
)
print(f"│ Decision: {'✅ ALLOWED' if result.allowed else '❌ DENIED'}")

# ── Show the audit log ──────────────────────────────────────────

print("└───────────────────────────────────────────────────┘")
print(f"\nAudit log written to: {AUDIT_LOG}")
print("Contents:\n")

with AUDIT_LOG.open() as f:
    for i, line in enumerate(f, 1):
        data = json.loads(line.strip())
        status = "ALLOW" if data["allowed"] else "DENY"
        print(
            f"  [{i}] [{status}] {data['resource']}:{data.get('action', '?')} "
            f"({data.get('failed_constraint', 'ok')}) [{data['execution_time_ms']:.2f}ms]"
        )
