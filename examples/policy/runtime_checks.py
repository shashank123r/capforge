"""CapForge Runtime Policy Engine — example.

Demonstrates the ``ACM.check()`` runtime authorization API.

Prerequisites:
    pip install capforge

Usage:
    python examples/policy/runtime_checks.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from capforge import ACM, Capability, Constraints, PolicyDecision


def print_result(label: str, result: PolicyDecision) -> None:
    """Pretty-print a policy decision."""
    icon = "✅" if result.allowed else "❌"
    print(f"  {icon} {label}")
    print(f"     Allowed:        {result.allowed}")
    print(f"     Reason:         {result.reason}")
    if result.failed_constraint:
        print(f"     Failed on:      {result.failed_constraint}")
    if result.remaining_budget:
        print(f"     Remaining:      {result.remaining_budget}")


def main() -> None:
    print("=" * 70)
    print("CapForge Runtime Policy Engine — Example")
    print("=" * 70)

    # Create an ACM with all constraint types
    acm = ACM.create(
        spiffe_id="spiffe://acme-corp.com/agent/support-bot",
        sponsor="alice@acme-corp.com",
        capabilities=[
            Capability(resource="github", action="search"),
            Capability(resource="github", action="create_issue"),
            Capability(resource="slack", action="send_message"),
        ],
        constraints=Constraints(
            max_cost_per_session=0.50,
            max_tokens_per_session=100_000,
            allowed_models=["gpt-5", "claude-4"],
            disallowed_tools=["delete_repo", "bulk_invite"],
            max_execution_seconds=300,
        ),
        ttl=3600,
    )

    print(f"\nAgent: {acm.spiffe_id}")
    print(f"Capabilities: {len(acm.capabilities_list)}")
    print(f"Constraints:  {acm.constraints_obj}")
    print()

    # ── Scenario 1: Allowed action ────────────────────────────
    print("-" * 70)
    print("Scenario 1: Authorized action within all limits")
    print("-" * 70)
    result = acm.check(
        resource="github",
        action="search",
        tool="github.search",
        cost=0.02,
        session_cost=0.05,
        session_tokens=500,
        model="gpt-5",
        execution_seconds=10,
    )
    print_result("Authorized action", result)

    # ── Scenario 2: Missing capability ────────────────────────
    print()
    print("-" * 70)
    print("Scenario 2: Missing capability (delete_repo not authorized)")
    print("-" * 70)
    result = acm.check(
        resource="github",
        action="delete_repo",
        tool="delete_repo",
        cost=0.01,
    )
    print_result("Missing capability", result)

    # ── Scenario 3: Budget exceeded ──────────────────────────
    print()
    print("-" * 70)
    print("Scenario 3: Session cost exceeds budget ($0.75 > $0.50)")
    print("-" * 70)
    result = acm.check(
        resource="github",
        action="search",
        cost=0.05,
        session_cost=0.75,
    )
    print_result("Budget exceeded", result)

    # ── Scenario 4: Blocked tool ─────────────────────────────
    print()
    print("-" * 70)
    print("Scenario 4: Disallowed tool (bulk_invite)")
    print("-" * 70)
    result = acm.check(
        resource="slack",
        action="send_message",
        tool="bulk_invite",
        cost=0.01,
    )
    print_result("Blocked tool", result)

    # ── Scenario 5: Invalid model ────────────────────────────
    print()
    print("-" * 70)
    print("Scenario 5: Model not in allowed_models (llama-3)")
    print("-" * 70)
    result = acm.check(
        resource="github",
        action="search",
        model="llama-3",
    )
    print_result("Invalid model", result)

    # ── Scenario 6: Execution timeout ────────────────────────
    print()
    print("-" * 70)
    print("Scenario 6: Execution time exceeds limit (600s > 300s)")
    print("-" * 70)
    result = acm.check(
        resource="github",
        action="search",
        execution_seconds=600,
    )
    print_result("Timeout", result)

    # ── Scenario 7: Expired ACM ──────────────────────────────
    print()
    print("-" * 70)
    print("Scenario 7: Expired ACM")
    print("-" * 70)
    short_acm = ACM.create(
        spiffe_id="spiffe://acme-corp.com/agent/ephemeral",
        sponsor="bob@acme-corp.com",
        capabilities=[Capability(resource="github", action="search")],
        ttl=0,
    )
    time.sleep(0.1)
    result = short_acm.check(resource="github", action="search")
    print_result("Expired ACM", result)

    # ── Summary ──────────────────────────────────────────────
    print()
    print("=" * 70)
    print("Summary: The policy engine evaluates capabilities,")
    print("temporal validity, budgets, model restrictions,")
    print("tool blocks, and execution time limits in a single call.")
    print("=" * 70)


if __name__ == "__main__":
    main()
