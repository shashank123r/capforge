"""Output formatters for ``AuditEvent``.

Provides formatter functions that convert an ``AuditEvent`` into
human-readable or machine-parseable output.

Each formatter is a callable ``(AuditEvent) -> str``.
"""

from __future__ import annotations

import json
from typing import Any

from capforge_audit.events import AuditEvent


def format_console(event: AuditEvent) -> str:
    """Format an ``AuditEvent`` as a human-readable console line.

    Output is single-line, colour-coded by outcome:
    - ``[ACM ALLOW]`` for authorized decisions
    - ``[ACM DENY]`` for denied decisions

    Example::

        [ACM ALLOW] agent=spiffe://org/bot sponsor=user@org.com resource=email action=send tool=send_email (took=0.51ms)
        [ACM DENY]  agent=spiffe://org/bot sponsor=user@org.com resource=admin action=shutdown (constraint=capability) (took=0.13ms)
    """
    status = "ALLOW" if event.allowed else "DENY"
    parts: list[str] = [
        f"agent={event.agent_spiffe_id}",
    ]

    if event.sponsor:
        parts.append(f"sponsor={event.sponsor}")
    if event.resource:
        parts.append(f"resource={event.resource}")
    if event.action:
        parts.append(f"action={event.action}")
    if event.tool:
        parts.append(f"tool={event.tool}")
    if event.failed_constraint:
        parts.append(f"constraint={event.failed_constraint}")
    if event.reason and not event.allowed:
        parts.append(f"reason={event.reason}")
    if event.remaining_budget:
        budget_str = ",".join(f"{k}={v}" for k, v in sorted(event.remaining_budget.items()))
        parts.append(f"budget=[{budget_str}]")

    timing = f"took={event.execution_time_ms:.2f}ms"
    return f"[ACM {status}] {' '.join(parts)} ({timing})"


def format_json(event: AuditEvent) -> str:
    """Format an ``AuditEvent`` as a single-line JSON string.

    The JSON output is compact (no indentation) for log aggregation
    pipelines. Timestamps are ISO 8601 UTC.
    """
    data: dict[str, Any] = {
        "type": "acm_authorization",
        "timestamp": event.timestamp,
        "agent_spiffe_id": event.agent_spiffe_id,
        "sponsor": event.sponsor,
        "allowed": event.allowed,
        "execution_time_ms": event.execution_time_ms,
    }

    if event.resource is not None:
        data["resource"] = event.resource
    if event.action is not None:
        data["action"] = event.action
    if event.tool is not None:
        data["tool"] = event.tool
    if event.reason is not None:
        data["reason"] = event.reason
    if event.failed_constraint is not None:
        data["failed_constraint"] = event.failed_constraint
    if event.remaining_budget:
        data["remaining_budget"] = event.remaining_budget
    if event.model is not None:
        data["model"] = event.model
    if event.cost is not None:
        data["cost"] = event.cost
    if event.session_cost is not None:
        data["session_cost"] = event.session_cost
    if event.session_tokens is not None:
        data["session_tokens"] = event.session_tokens
    if event.execution_seconds is not None:
        data["execution_seconds"] = event.execution_seconds
    if event.metadata:
        data["metadata"] = event.metadata

    return json.dumps(data, default=str, sort_keys=True)


def format_event(event: AuditEvent) -> str:
    """Default formatter: human-readable block.

    Includes all available fields, one per line. Use this for
    file or logging output where multi-line is acceptable.

    Example::

        ┌─ ACM Authorization ──────────────────────────
        │ Timestamp:  2026-07-22T12:00:00Z
        │ Agent:      spiffe://org/agent/bot
        │ Sponsor:    user@org.com
        │ Resource:   email
        │ Action:     send
        │ Allowed:    True
        │ Duration:   0.51ms
        └──────────────────────────────────────────────
    """
    lines: list[str] = [
        "┌─ ACM Authorization ──────────────────────────",
        f"│ Timestamp:  {event.timestamp}",
        f"│ Agent:      {event.agent_spiffe_id}",
        f"│ Sponsor:    {event.sponsor}",
    ]

    if event.resource:
        lines.append(f"│ Resource:   {event.resource}")
    if event.action:
        lines.append(f"│ Action:     {event.action}")
    if event.tool:
        lines.append(f"│ Tool:       {event.tool}")

    lines.append(f"│ Allowed:    {'True' if event.allowed else 'False'}")
    lines.append(f"│ Duration:   {event.execution_time_ms:.2f}ms")

    if event.failed_constraint:
        lines.append(f"│ Deny cause: {event.failed_constraint}")
    if event.reason:
        lines.append(f"│ Reason:     {event.reason}")
    if event.remaining_budget:
        budget_str = ", ".join(f"{k}={v}" for k, v in sorted(event.remaining_budget.items()))
        lines.append(f"│ Budget:     {budget_str}")
    if event.model:
        lines.append(f"│ Model:      {event.model}")
    if event.cost is not None:
        lines.append(f"│ Cost:       ${event.cost:.4f}")
    if event.session_cost is not None:
        lines.append(f"│ Sess.Cost:  ${event.session_cost:.4f}")
    if event.session_tokens is not None:
        lines.append(f"│ Sess.Tokens:{event.session_tokens}")

    lines.append("└──────────────────────────────────────────────")
    return "\n".join(lines)
