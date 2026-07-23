"""FastAPI routes for the Policy Server REST API."""

# mypy: disable-error-code="untyped-decorator"
# FastAPI route decorators (@router.get, @router.post, etc.) are
# intentionally untyped — this is a known FastAPI limitation.

from __future__ import annotations

import time
import logging
from typing import Any


from fastapi import APIRouter, Depends, Query  # type: ignore[attr-defined]
from fastapi.responses import PlainTextResponse
from sqlalchemy import text as sql_text

from capforge_server.auth import AuthDependency
from capforge_server.exceptions import ACMValidationException, NotFoundException
from capforge_server.models import (
    ACMCreateRequest,
    ACMDeleteResponse,
    ACMListResponse,
    ACMManifestListItem,
    ACMManifestResponse,
    ACMRevokeResponse,
    ACMUpdateRequest,
    AuditEntryResponse,
    HealthResponse,
    RotateKeyResponse,
    SignResponse,
    SigningKeyListResponse,
    SigningKeyResponse,
)
from capforge_server.signing import SigningManager
from capforge_server.storage import Database

logger = logging.getLogger("capforge_server.routes")

_START_TIME = time.time()


def _parse_manifest(manifest_dict: dict[str, Any]) -> dict[str, Any]:
    """Validate and sanitize a manifest dictionary.

    Currently performs basic validation. Future versions will integrate
    with the ACM specification validator.
    """
    if not isinstance(manifest_dict, dict):
        raise ACMValidationException("Manifest must be a JSON object")
    if "capabilities" not in manifest_dict:
        raise ACMValidationException("Manifest must contain a 'capabilities' field")
    if not isinstance(manifest_dict["capabilities"], list):
        raise ACMValidationException("'capabilities' must be a list")
    if "agent" not in manifest_dict:
        raise ACMValidationException("Manifest must contain an 'agent' field")
    return manifest_dict


# ── Router Factory ────────────────────────────────────────────────


def create_router(
    database: Database,
    signing_manager: SigningManager,
    auth: AuthDependency,
) -> APIRouter:
    """Create the FastAPI router with all ACM endpoints.

    Parameters
    ----------
    database:
        The database factory for repository access.
    signing_manager:
        The signing manager for ACM signature operations.
    auth:
        The authentication dependency.

    Returns
    -------
    APIRouter
        Configured router with all endpoints.
    """
    router = APIRouter()

    # ╔══════════════════════════════════════════════════════════════╗
    # ║  IMPORTANT: Route Ordering                                ║
    # ║  Routes with path suffixes (/sign, /revoke, /versions)    ║
    # ║  MUST come BEFORE the catch-all {agent_spiffe_id:path}.   ║
    # ║  Otherwise Starlette's :path converter greedily matches   ║
    # ║  everything and the specific routes never get called.     ║
    # ╚══════════════════════════════════════════════════════════════╝

    # ── Create ACM ────────────────────────────────────────────────

    @router.post("/acm", response_model=ACMManifestResponse, status_code=201)
    def create_acm(
        body: ACMCreateRequest,
        actor: str = Depends(auth),
    ) -> dict[str, Any]:
        """Create a new ACM manifest."""
        _parse_manifest(body.manifest)
        with database.session as session:
            repo = database.acm_repo(session)
            result = repo.create(body.agent_spiffe_id, body.manifest)
            audit_repo = database.audit_log_repo(session)
            audit_repo.log(
                action="acm.create",
                agent_spiffe_id=body.agent_spiffe_id,
                actor=actor,
                details={"version": result["version"]},
            )
            return result

    # ── List ACMs ─────────────────────────────────────────────────

    @router.get("/acm", response_model=ACMListResponse)
    def list_acm(
        skip: int = Query(0, ge=0),
        limit: int = Query(100, ge=1, le=1000),
        include_revoked: bool = Query(True),
        search: str | None = Query(None),
        actor: str = Depends(auth),
    ) -> dict[str, Any]:
        """List ACM manifests with optional search."""
        with database.session as session:
            repo = database.acm_repo(session)
            if search:
                items = repo.search(search)
                total = len(items)
            else:
                items, total = repo.list_all(
                    skip=skip, limit=limit, include_revoked=include_revoked
                )
            return {
                "items": [ACMManifestListItem(**item) for item in items],
                "total": total,
            }

    # ── Suffix routes (must come before catch-all) ────────────────

    @router.get("/acm/{agent_spiffe_id:path}/versions", response_model=list[dict[str, Any]])
    def get_acm_versions(
        agent_spiffe_id: str,
        actor: str = Depends(auth),
    ) -> list[dict[str, Any]]:
        """Get version history for an ACM manifest."""
        with database.session as session:
            repo = database.acm_repo(session)
            versions = repo.get_versions(agent_spiffe_id)
            return versions

    @router.post("/acm/{agent_spiffe_id:path}/sign", response_model=SignResponse)
    def sign_acm(
        agent_spiffe_id: str,
        actor: str = Depends(auth),
    ) -> dict[str, Any]:
        """Sign an existing ACM manifest with the active key."""
        with database.session as session:
            repo = database.acm_repo(session)
            manifest = repo.get(agent_spiffe_id)
            if manifest is None:
                raise NotFoundException(agent_spiffe_id)

            manifest_dict = manifest["manifest"]
            kid, signature = signing_manager.sign_manifest(manifest_dict)
            manifest_dict["signature"] = signature
            manifest_dict["kid"] = kid

            repo.update(agent_spiffe_id, manifest_dict)

            audit_repo = database.audit_log_repo(session)
            audit_repo.log(
                action="acm.sign",
                agent_spiffe_id=agent_spiffe_id,
                actor=actor,
                details={"kid": kid},
            )

            return {
                "agent_spiffe_id": agent_spiffe_id,
                "kid": kid,
                "signature": signature,
            }

    @router.post("/acm/{agent_spiffe_id:path}/revoke", response_model=ACMRevokeResponse)
    def revoke_acm(
        agent_spiffe_id: str,
        actor: str = Depends(auth),
    ) -> dict[str, Any]:
        """Revoke an ACM manifest."""
        with database.session as session:
            repo = database.acm_repo(session)
            revoked = repo.revoke(agent_spiffe_id)
            if not revoked:
                raise NotFoundException(agent_spiffe_id)
            audit_repo = database.audit_log_repo(session)
            audit_repo.log(
                action="acm.revoke",
                agent_spiffe_id=agent_spiffe_id,
                actor=actor,
            )
            return {
                "agent_spiffe_id": agent_spiffe_id,
                "revoked": True,
                "message": "ACM manifest revoked",
            }

    # ── Catch-all ACM routes (must come after suffix routes) ──────

    @router.get("/acm/{agent_spiffe_id:path}", response_model=ACMManifestResponse)
    def get_acm(
        agent_spiffe_id: str,
        actor: str = Depends(auth),
    ) -> dict[str, Any]:
        """Fetch an ACM manifest by agent SPIFFE ID."""
        with database.session as session:
            repo = database.acm_repo(session)
            result = repo.get(agent_spiffe_id)
            if result is None:
                raise NotFoundException(agent_spiffe_id)
            return result

    @router.put("/acm/{agent_spiffe_id:path}", response_model=ACMManifestResponse)
    def update_acm(
        agent_spiffe_id: str,
        body: ACMUpdateRequest,
        actor: str = Depends(auth),
    ) -> dict[str, Any]:
        """Update an existing ACM manifest."""
        _parse_manifest(body.manifest)
        with database.session as session:
            repo = database.acm_repo(session)
            result = repo.update(agent_spiffe_id, body.manifest)
            audit_repo = database.audit_log_repo(session)
            audit_repo.log(
                action="acm.update",
                agent_spiffe_id=agent_spiffe_id,
                actor=actor,
                details={"version": result["version"]},
            )
            return result

    @router.delete("/acm/{agent_spiffe_id:path}", response_model=ACMDeleteResponse)
    def delete_acm(
        agent_spiffe_id: str,
        actor: str = Depends(auth),
    ) -> dict[str, Any]:
        """Delete an ACM manifest."""
        with database.session as session:
            repo = database.acm_repo(session)
            deleted = repo.delete(agent_spiffe_id)
            if not deleted:
                raise NotFoundException(agent_spiffe_id)
            audit_repo = database.audit_log_repo(session)
            audit_repo.log(
                action="acm.delete",
                agent_spiffe_id=agent_spiffe_id,
                actor=actor,
            )
            return {"message": f"ACM manifest deleted: {agent_spiffe_id}"}

    # ── Key Management ────────────────────────────────────────────

    @router.get("/keys", response_model=SigningKeyListResponse)
    def list_keys(
        actor: str = Depends(auth),
    ) -> dict[str, Any]:
        """List all signing keys."""
        keys_info = signing_manager.keys_info
        with database.session as session:
            key_repo = database.signing_key_repo(session)
            db_keys = key_repo.get_all_keys()
            # Merge DB metadata with in-memory metadata
            seen_kids = {k["kid"] for k in keys_info}
            for db_key in db_keys:
                if db_key["kid"] not in seen_kids:
                    keys_info.append(db_key)
        return {
            "keys": [SigningKeyResponse(**k) for k in keys_info],
            "active_kid": signing_manager.active_kid,
        }

    @router.post("/keys/rotate", response_model=RotateKeyResponse)
    def rotate_keys(
        actor: str = Depends(auth),
    ) -> dict[str, Any]:
        """Rotate the active signing key."""
        old_kid, new_kid = signing_manager.rotate_key()
        # Store the new key's public key in the database
        pub_key_pem = signing_manager.get_public_key_pem(new_kid)
        if pub_key_pem:
            with database.session as session:
                key_repo = database.signing_key_repo(session)
                key_repo.store_key(new_kid, pub_key_pem)
                key_repo.deactivate_key(old_kid)
                audit_repo = database.audit_log_repo(session)
                audit_repo.log(
                    action="key.rotate",
                    actor=actor,
                    details={"old_kid": old_kid, "new_kid": new_kid},
                )
        return {
            "old_kid": old_kid,
            "new_kid": new_kid,
            "message": "Signing key rotated",
        }

    # ── Health ────────────────────────────────────────────────────

    @router.get("/health", response_model=HealthResponse)
    def health_check() -> dict[str, Any]:
        """Health check endpoint."""
        db_status = "connected"
        try:
            with database.session as session:
                session.execute(sql_text("SELECT 1"))
        except Exception:
            db_status = "disconnected"

        return {
            "status": "ok" if db_status == "connected" else "degraded",
            "version": "0.4.0",
            "database": db_status,
            "uptime_seconds": time.time() - _START_TIME,
        }

    # ── Metrics ───────────────────────────────────────────────────

    @router.get("/metrics", response_class=PlainTextResponse)
    def metrics() -> str:
        """Prometheus-style metrics endpoint."""
        with database.session as session:
            acm_repo = database.acm_repo(session)
            all_items, total_acms = acm_repo.list_all(limit=10000)
            active_acms = sum(1 for item in all_items if not item["revoked"])
            revoked_acms = total_acms - active_acms

            key_repo = database.signing_key_repo(session)
            all_keys = key_repo.get_all_keys()
            active_keys = sum(1 for k in all_keys if k["active"])

            audit_repo = database.audit_log_repo(session)
            _, total_audit = audit_repo.get_recent(limit=1)

        uptime = time.time() - _START_TIME
        return _format_prometheus(
            total_acms=total_acms,
            active_acms=active_acms,
            revoked_acms=revoked_acms,
            total_keys=len(all_keys),
            active_keys=active_keys,
            total_audit_entries=total_audit,
            uptime_seconds=uptime,
        )

    # ── Audit Log ─────────────────────────────────────────────────

    @router.get("/audit", response_model=list[AuditEntryResponse])
    def list_audit_logs(
        skip: int = Query(0, ge=0),
        limit: int = Query(100, ge=1, le=1000),
        actor: str = Depends(auth),
    ) -> list[dict[str, Any]]:
        """List recent audit log entries."""
        with database.session as session:
            audit_repo = database.audit_log_repo(session)
            items, _ = audit_repo.get_recent(skip=skip, limit=limit)
            return items

    return router


def _format_prometheus(
    total_acms: int,
    active_acms: int,
    revoked_acms: int,
    total_keys: int,
    active_keys: int,
    total_audit_entries: int,
    uptime_seconds: float,
) -> str:
    """Format metrics as Prometheus-compatible plain text."""
    return (
        "# HELP capforge_acm_total Total number of ACM manifests\n"
        f"# TYPE capforge_acm_total gauge\n"
        f"capforge_acm_total {total_acms}\n"
        f"\n"
        f"# HELP capforge_acm_active Number of active (non-revoked) ACM manifests\n"
        f"# TYPE capforge_acm_active gauge\n"
        f"capforge_acm_active {active_acms}\n"
        f"\n"
        f"# HELP capforge_acm_revoked Number of revoked ACM manifests\n"
        f"# TYPE capforge_acm_revoked gauge\n"
        f"capforge_acm_revoked {revoked_acms}\n"
        f"\n"
        f"# HELP capforge_keys_total Total number of signing keys\n"
        f"# TYPE capforge_keys_total gauge\n"
        f"capforge_keys_total {total_keys}\n"
        f"\n"
        f"# HELP capforge_keys_active Number of active signing keys\n"
        f"# TYPE capforge_keys_active gauge\n"
        f"capforge_keys_active {active_keys}\n"
        f"\n"
        f"# HELP capforge_audit_entries_total Total number of audit log entries\n"
        f"# TYPE capforge_audit_entries_total counter\n"
        f"capforge_audit_entries_total {total_audit_entries}\n"
        f"\n"
        f"# HELP capforge_uptime_seconds Server uptime in seconds\n"
        f"# TYPE capforge_uptime_seconds gauge\n"
        f"capforge_uptime_seconds {uptime_seconds:.2f}\n"
    )
