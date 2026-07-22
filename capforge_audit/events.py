"""Audit event models for CapForge authorization decisions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AuditEvent:
    """A structured record of an authorization decision.

    Every ``ACM.check()`` call produces one ``AuditEvent`` containing
    the full context of the decision: who requested what, the outcome,
    and all evaluation details.

    Attributes
    ----------
    timestamp:
        When the decision was made (UTC ISO 8601).
    agent_spiffe_id:
        SPIFFE ID of the agent being authorized.
    sponsor:
        Human sponsor of the ACM manifest.
    resource:
        Resource being accessed.
    action:
        Action being performed.
    tool:
        Tool name (if any).
    allowed:
        Whether the action was authorized.
    reason:
        Human-readable explanation of the decision.
    failed_constraint:
        Which constraint was violated (if any).
    execution_time_ms:
        How long the evaluation took in milliseconds.
    remaining_budget:
        Remaining budget after the check.
    model:
        Model name checked against allowed_models.
    cost:
        Cost of this single action in USD.
    session_cost:
        Total session cost in USD.
    session_tokens:
        Total session tokens.
    execution_seconds:
        Execution time so far in seconds.
    metadata:
        Additional context (implementation-specific).
    """

    timestamp: str
    agent_spiffe_id: str
    sponsor: str
    resource: str | None = None
    action: str | None = None
    tool: str | None = None
    allowed: bool = False
    reason: str | None = None
    failed_constraint: str | None = None
    execution_time_ms: float = 0.0
    remaining_budget: dict[str, float] = field(default_factory=dict)
    model: str | None = None
    cost: float | None = None
    session_cost: float | None = None
    session_tokens: int | None = None
    execution_seconds: float | None = None
    metadata: dict[str, Any] | None = None
