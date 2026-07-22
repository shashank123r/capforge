"""Pydantic data models for the ACM protocol.

This module contains the data models that represent the ACM protocol's
core data structures. ``Capability`` and ``Constraints`` are public
classes re-exported from ``capforge``. ``_ACMModel`` is the internal
Pydantic model used by the ``ACM`` wrapper class.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class Capability(BaseModel):
    """A single capability granted to an agent.

    ``resource`` and ``action`` together define what the agent is allowed to do.
    Optional ``constraints`` further scope the capability.

    Example::

        Capability(resource="knowledge_base", action="read")
        Capability(resource="tickets", action="write",
                   constraints={"status": "resolved_only"})
    """

    resource: str = Field(
        description="Resource type to access (e.g., 'knowledge_base', 'tickets')."
    )
    action: str = Field(
        description="Action to perform on the resource (e.g., 'read', 'write', 'execute')."
    )
    constraints: dict[str, str] | None = Field(
        default=None,
        description="Optional key-value scoping constraints (e.g., {'status': 'resolved_only'}).",
    )


class Constraints(BaseModel):
    """Global constraints that apply to all capabilities in a manifest.

    All fields are optional. When a field is ``None``, no constraint is
    applied for that dimension.
    """

    max_cost_per_session: float | None = Field(
        default=None,
        ge=0,
        description="Maximum USD cost allowed per session.",
    )
    max_tokens_per_session: int | None = Field(
        default=None,
        ge=0,
        description="Maximum tokens allowed per session.",
    )
    allowed_models: list[str] | None = Field(
        default=None,
        description="If set, only these model names are permitted.",
    )
    disallowed_tools: list[str] | None = Field(
        default=None,
        description="Tool names that are always forbidden.",
    )
    max_execution_seconds: int | None = Field(
        default=None,
        ge=0,
        description="Maximum wall-clock execution time in seconds.",
    )


class _AgentInfo(BaseModel):
    """Internal model: identifies the AI agent this manifest governs."""

    spiffe_id: str = Field(
        description="SPIFFE-compatible workload identifier.",
        pattern=r"^spiffe://",
    )
    model: str | None = Field(
        default=None,
        description="LLM model name (e.g., 'gpt-5', 'claude-4').",
    )
    provider: str | None = Field(
        default=None,
        description="Model provider (e.g., 'openai', 'anthropic').",
    )


class _ACMModel(BaseModel):
    """Internal Pydantic model representing an ACM document.

    This model handles structural validation (SPIFFE patterns, version const,
    minimum capabilities). Business-logic validation (temporal bounds,
    delegation chain) is handled by ``_validator``.
    """

    acm_version: str = Field(
        default="1.0",
        description="Protocol version. Must be '1.0' for this revision.",
    )
    agent: _AgentInfo = Field(description="The AI agent this manifest applies to.")
    human_sponsor: str = Field(description="Email or SPIFFE ID of the responsible human or team.")
    capabilities: list[Capability] = Field(
        description="Capabilities granted to the agent (at least one required).",
        min_length=1,
    )
    constraints: Constraints | None = Field(
        default=None,
        description="Optional global constraints.",
    )
    delegation_chain: list[str] | None = Field(
        default=None,
        description="Ordered SPIFFE IDs representing the delegation path.",
    )
    issuer: str = Field(
        description="SPIFFE ID of the entity that signed this manifest.",
        pattern=r"^spiffe://",
    )
    expires_at: datetime = Field(description="ISO 8601 UTC expiration timestamp.")
    not_before: datetime | None = Field(
        default=None,
        description="ISO 8601 UTC timestamp before which this is invalid.",
    )
    signature: str | None = Field(
        default=None,
        description="Base64-encoded Ed25519 signature.",
    )
    metadata: dict[str, Any] | None = Field(
        default=None,
        description="Extension point for implementation-specific metadata.",
    )

    @field_validator("acm_version")
    @classmethod
    def _validate_version(cls, v: str) -> str:
        if v != "1.0":
            msg = f"Unsupported ACM version: {v!r}. Only '1.0' is supported."
            raise ValueError(msg)
        return v

    @field_validator("capabilities")
    @classmethod
    def _validate_capabilities_not_empty(cls, v: list[Capability]) -> list[Capability]:
        if not v:
            msg = "At least one capability is required."
            raise ValueError(msg)
        return v

    def is_expired(self, reference_time: datetime | None = None) -> bool:
        """Return True if the current time is past ``expires_at``."""
        now = reference_time or datetime.now(UTC)
        expires = (
            self.expires_at.replace(tzinfo=UTC)
            if self.expires_at.tzinfo is None
            else self.expires_at
        )
        ref = now.replace(tzinfo=UTC) if now.tzinfo is None else now
        return ref > expires

    def is_valid_now(self, reference_time: datetime | None = None) -> bool:
        """Return True if the document is within its validity window."""
        now = reference_time or datetime.now(UTC)
        if self.is_expired(now):
            return False
        if self.not_before is not None:
            ref = now.replace(tzinfo=UTC) if now.tzinfo is None else now
            nb = (
                self.not_before.replace(tzinfo=UTC)
                if self.not_before.tzinfo is None
                else self.not_before
            )
            if ref < nb:
                return False
        return True
