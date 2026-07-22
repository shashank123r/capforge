"""Pydantic models for the Policy Server API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ── ACM Models ───────────────────────────────────────────────────


class ACMManifestResponse(BaseModel):
    """Response returned when fetching an ACM manifest."""

    id: int
    agent_spiffe_id: str
    manifest: dict[str, Any]
    version: int
    revoked: bool
    signature: str | None = None
    kid: str | None = None
    created_at: datetime
    updated_at: datetime


class ACMManifestListItem(BaseModel):
    """Summary item for listing ACM manifests."""

    id: int
    agent_spiffe_id: str
    version: int
    revoked: bool
    created_at: datetime
    updated_at: datetime
    capability_count: int = 0
    sponsor: str | None = None


class ACMCreateRequest(BaseModel):
    """Request body for creating a new ACM manifest."""

    agent_spiffe_id: str = Field(..., description="SPIFFE ID of the agent")
    manifest: dict[str, Any] = Field(..., description="The ACM document as JSON")


class ACMUpdateRequest(BaseModel):
    """Request body for updating an existing ACM manifest."""

    manifest: dict[str, Any] = Field(..., description="The updated ACM document as JSON")


class ACMListResponse(BaseModel):
    """Response for listing ACM manifests."""

    items: list[ACMManifestListItem]
    total: int


class ACMRevokeResponse(BaseModel):
    """Response after revoking an ACM manifest."""

    agent_spiffe_id: str
    revoked: bool = True
    message: str = "ACM manifest revoked"


class ACMDeleteResponse(BaseModel):
    """Response after deleting an ACM manifest."""

    message: str


# ── Signing Models ───────────────────────────────────────────────


class SigningKeyResponse(BaseModel):
    """Information about a signing key."""

    kid: str
    active: bool
    created_at: datetime
    rotated_at: datetime | None = None


class SigningKeyListResponse(BaseModel):
    """Response for listing signing keys."""

    keys: list[SigningKeyResponse]
    active_kid: str | None = None


class SignResponse(BaseModel):
    """Response after signing an ACM manifest."""

    agent_spiffe_id: str
    kid: str
    signature: str
    message: str = "ACM manifest signed"


class RotateKeyResponse(BaseModel):
    """Response after rotating signing keys."""

    old_kid: str
    new_kid: str
    message: str = "Signing key rotated"


# ── Health / Metrics ─────────────────────────────────────────────


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "ok"
    version: str = "0.4.0"
    database: str = "connected"
    uptime_seconds: float = 0.0


class MetricsResponse(BaseModel):
    """Prometheus-style metrics response."""

    total_acms: int
    active_acms: int
    revoked_acms: int
    total_keys: int
    active_keys: int
    total_audit_entries: int


# ── Audit Models ─────────────────────────────────────────────────


class AuditEntryResponse(BaseModel):
    """An audit log entry."""

    id: int
    agent_spiffe_id: str | None = None
    action: str
    actor: str | None = None
    details: dict[str, Any] | None = None
    created_at: datetime
