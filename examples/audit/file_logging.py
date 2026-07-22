#!/usr/bin/env python3
"""File-based audit logging example.

Demonstrates how to log authorization decisions as formatted text
to a file using CapForge's audit logger.

Usage:
    python examples/audit/file_logging.py
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from capforge import ACM, Capability, Constraints
from capforge_audit import AuditEvent, AuditLogger

FileHandler = Callable[[AuditEvent], None]


def file_handler(path: str | Path) -> FileHandler:
    """Create a handler that writes formatted audit text to a file."""
    resolved = Path(path)

    def _handler(event: AuditEvent) -> None:
        try:
            with resolved.open("a") as f:
                status = "ALLOW" if event.allowed else "DENY "
                f.write(f"[{event.timestamp}] {status} {event.agent_spiffe_id} | ")
                if event.resource:
                    f.write(f"{event.resource}:{event.action or '?'} | ")
                if event.tool:
                    f.write(f"tool={event.tool} | ")
                if event.failed_constraint:
                    f.write(f"constraint={event.failed_constraint} | ")
                f.write(f"{event.execution_time_ms:.2f}ms\n")
        except Exception:
            pass

    return _handler


# ── Setup ─────────────────────────────────────────────────────────

AUDIT_LOG = Path(__file__).parent / "audit_log.txt"

acm = ACM.create(
    spiffe_id="spiffe://acme.org/agent/bot",
    sponsor="dev@acme.org",
    capabilities=[
        Capability(resource="email", action="send"),
        Capability(resource="database", action="read"),
    ],
    ttl=3600,
)

logger = AuditLogger(handlers=[file_handler(AUDIT_LOG)])

# ── Scenario 1: Authorized ───────────────────────────────────────

print("File Audit Logging Demo")
print("=" * 50)
result = acm.check(resource="email", action="send", logger=logger)
print(f"  ALLOWED — email:send (result.allowed={result.allowed})")

# ── Scenario 2: Unauthorized ─────────────────────────────────────

result = acm.check(resource="admin", action="shutdown", logger=logger)
print(f"  DENIED  — admin:shutdown (result.allowed={result.allowed})")

# ── Scenario 3: Budget exceeded ─────────────────────────────────

acm_budget = ACM.create(
    spiffe_id="spiffe://acme.org/agent/bot",
    sponsor="dev@acme.org",
    capabilities=[Capability(resource="email", action="send")],
    constraints=Constraints(max_cost_per_session=0.05),
    ttl=3600,
)

result = acm_budget.check(resource="email", action="send", cost=1.00, logger=logger)
print(f"  DENIED  — cost=1.00 exceeds budget (reason={result.reason})")

# ── Show the audit log ──────────────────────────────────────────

print()
print(f"Audit log written to: {AUDIT_LOG}")
print("Contents:")
print("-" * 50)

if AUDIT_LOG.exists():
    print(AUDIT_LOG.read_text())
