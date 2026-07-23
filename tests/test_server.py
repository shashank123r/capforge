"""Comprehensive tests for the CapForge Policy Server."""

from __future__ import annotations

import tempfile
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from capforge_server import create_app

# ── Fixtures ──────────────────────────────────────────────────────

BEARER_TOKEN = "test-token-123"
API_KEY = "test-api-key-456"


@pytest.fixture
def db_path() -> Generator[str, None, None]:
    """Create a temporary SQLite database file."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = Path(f.name)
    yield str(path)
    if path.exists():
        path.unlink()


@pytest.fixture
def app(db_path: str) -> Any:
    """Create a test FastAPI application with a temporary database."""
    return create_app(
        database_url=f"sqlite:///{db_path}",
        bearer_token=BEARER_TOKEN,
        log_level="error",
    )


@pytest.fixture
def client(app: Any) -> Generator[TestClient, None, None]:
    """Create a test client."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def auth_headers() -> dict[str, str]:
    """Headers for authenticated requests."""
    return {"Authorization": f"Bearer {BEARER_TOKEN}"}


@pytest.fixture
def sample_manifest() -> dict[str, Any]:
    """A sample ACM manifest for testing."""
    return {
        "acm_version": "0.1.0",
        "agent": {
            "spiffe_id": "spiffe://example.org/agent/test-bot",
            "model": "gpt-5",
            "provider": "openai",
        },
        "human_sponsor": "dev@example.com",
        "issuer": "spiffe://example.org/policy-server",
        "capabilities": [
            {"resource": "email", "action": "send", "constraints": {"max_recipients": 10}},
            {"resource": "database", "action": "read"},
            {"resource": "github", "action": "search"},
        ],
        "expires_at": "2030-12-31T23:59:59Z",
        "not_before": "2024-01-01T00:00:00Z",
    }


# ── Health & Root ─────────────────────────────────────────────────


class TestHealth:
    """Health and root endpoint tests."""

    def test_root(self, client: TestClient) -> None:
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "CapForge Policy Server"
        assert data["version"] == "0.4.0"

    def test_health(self, client: TestClient, auth_headers: dict[str, str]) -> None:
        response = client.get("/health", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["database"] == "connected"
        assert data["uptime_seconds"] > 0

    def test_health_no_auth(self, client: TestClient) -> None:
        response = client.get("/health")
        assert response.status_code == 200  # Health is unauthenticated


# ── Authentication ────────────────────────────────────────────────


class TestAuthentication:
    """Authentication tests."""

    def test_missing_auth(self, client: TestClient, sample_manifest: dict[str, Any]) -> None:
        """Requests without auth should fail."""
        response = client.post(
            "/acm",
            json={"agent_spiffe_id": "spiffe://test/bot", "manifest": sample_manifest},
        )
        assert response.status_code == 401
        assert "Authentication required" in response.text

    def test_invalid_bearer(self, client: TestClient, sample_manifest: dict[str, Any]) -> None:
        """Invalid bearer token should be rejected."""
        response = client.post(
            "/acm",
            json={"agent_spiffe_id": "spiffe://test/bot", "manifest": sample_manifest},
            headers={"Authorization": "Bearer wrong-token"},
        )
        assert response.status_code == 401

    def test_valid_auth(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Valid bearer token should succeed."""
        response = client.post(
            "/acm",
            json={"agent_spiffe_id": "spiffe://test/bot", "manifest": sample_manifest},
            headers=auth_headers,
        )
        assert response.status_code == 201


# ── ACM CRUD ──────────────────────────────────────────────────────


class TestACMCrud:
    """ACM CRUD operation tests."""

    AGENT_ID = "spiffe://acme.org/agent/deploy-bot"

    def test_create_acm(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Create a new ACM manifest."""
        response = client.post(
            "/acm",
            json={"agent_spiffe_id": self.AGENT_ID, "manifest": sample_manifest},
            headers=auth_headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["agent_spiffe_id"] == self.AGENT_ID
        assert data["version"] == 1
        assert data["revoked"] is False
        assert "id" in data
        assert data["manifest"]["acm_version"] == "0.1.0"

    def test_create_duplicate(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Creating a duplicate ACM should fail."""
        client.post(
            "/acm",
            json={"agent_spiffe_id": self.AGENT_ID, "manifest": sample_manifest},
            headers=auth_headers,
        )
        response = client.post(
            "/acm",
            json={"agent_spiffe_id": self.AGENT_ID, "manifest": sample_manifest},
            headers=auth_headers,
        )
        assert response.status_code == 409

    def test_get_acm(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Get an ACM by SPIFFE ID."""
        client.post(
            "/acm",
            json={"agent_spiffe_id": self.AGENT_ID, "manifest": sample_manifest},
            headers=auth_headers,
        )
        response = client.get(f"/acm/{self.AGENT_ID}", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["agent_spiffe_id"] == self.AGENT_ID
        assert data["version"] == 1

    def test_get_nonexistent(self, client: TestClient, auth_headers: dict[str, str]) -> None:
        """Getting a nonexistent ACM should return 404."""
        response = client.get("/acm/spiffe://nonexistent/agent", headers=auth_headers)
        assert response.status_code == 404

    def test_update_acm(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Update an existing ACM manifest."""
        client.post(
            "/acm",
            json={"agent_spiffe_id": self.AGENT_ID, "manifest": sample_manifest},
            headers=auth_headers,
        )
        updated_manifest = dict(sample_manifest)
        updated_manifest["human_sponsor"] = "new-sponsor@example.com"
        response = client.put(
            f"/acm/{self.AGENT_ID}",
            json={"manifest": updated_manifest},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["version"] == 2
        assert data["manifest"]["human_sponsor"] == "new-sponsor@example.com"

    def test_delete_acm(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Delete an ACM manifest."""
        client.post(
            "/acm",
            json={"agent_spiffe_id": self.AGENT_ID, "manifest": sample_manifest},
            headers=auth_headers,
        )
        response = client.delete(f"/acm/{self.AGENT_ID}", headers=auth_headers)
        assert response.status_code == 200
        # Verify it's gone
        response = client.get(f"/acm/{self.AGENT_ID}", headers=auth_headers)
        assert response.status_code == 404

    def test_list_acm(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """List all ACM manifests."""
        for i in range(3):
            client.post(
                "/acm",
                json={
                    "agent_spiffe_id": f"spiffe://acme.org/agent/bot-{i}",
                    "manifest": sample_manifest,
                },
                headers=auth_headers,
            )
        response = client.get("/acm", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3
        assert len(data["items"]) == 3

    def test_search_acm(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Search ACM manifests by agent ID."""
        client.post(
            "/acm",
            json={"agent_spiffe_id": "spiffe://search/agent/find-me", "manifest": sample_manifest},
            headers=auth_headers,
        )
        client.post(
            "/acm",
            json={"agent_spiffe_id": "spiffe://other/agent/hidden", "manifest": sample_manifest},
            headers=auth_headers,
        )
        response = client.get("/acm?search=find-me", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert "find-me" in data["items"][0]["agent_spiffe_id"]

    def test_invalid_manifest(self, client: TestClient, auth_headers: dict[str, str]) -> None:
        """Creating with an invalid manifest should fail."""
        response = client.post(
            "/acm",
            json={"agent_spiffe_id": "spiffe://test/bot", "manifest": {"bad": "data"}},
            headers=auth_headers,
        )
        assert response.status_code == 422


# ── ACM Signing ───────────────────────────────────────────────────


class TestSigning:
    """ACM signing tests."""

    AGENT_ID = "spiffe://acme.org/agent/signed-bot"

    def test_sign_acm(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Sign an existing ACM manifest."""
        client.post(
            "/acm",
            json={"agent_spiffe_id": self.AGENT_ID, "manifest": sample_manifest},
            headers=auth_headers,
        )
        response = client.post(f"/acm/{self.AGENT_ID}/sign", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["agent_spiffe_id"] == self.AGENT_ID
        assert "kid" in data
        assert len(data["signature"]) > 20

    def test_sign_nonexistent(self, client: TestClient, auth_headers: dict[str, str]) -> None:
        """Signing a nonexistent ACM should fail."""
        response = client.post("/acm/spiffe://nonexistent/sign", headers=auth_headers)
        assert response.status_code == 404

    def test_sign_persists(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Signing should persist the signature in the database."""
        client.post(
            "/acm",
            json={"agent_spiffe_id": self.AGENT_ID, "manifest": sample_manifest},
            headers=auth_headers,
        )
        client.post(f"/acm/{self.AGENT_ID}/sign", headers=auth_headers)
        response = client.get(f"/acm/{self.AGENT_ID}", headers=auth_headers)
        data = response.json()
        assert data["signature"] is not None
        assert data["kid"] is not None


# ── ACM Revocation ────────────────────────────────────────────────


class TestRevocation:
    """ACM revocation tests."""

    AGENT_ID = "spiffe://acme.org/agent/revocable-bot"

    def test_revoke_acm(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Revoke an ACM manifest."""
        client.post(
            "/acm",
            json={"agent_spiffe_id": self.AGENT_ID, "manifest": sample_manifest},
            headers=auth_headers,
        )
        response = client.post(f"/acm/{self.AGENT_ID}/revoke", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["revoked"] is True

        # Verify revoked status
        response = client.get(f"/acm/{self.AGENT_ID}", headers=auth_headers)
        assert response.json()["revoked"] is True

    def test_revoke_nonexistent(self, client: TestClient, auth_headers: dict[str, str]) -> None:
        """Revoking a nonexistent ACM should fail."""
        response = client.post("/acm/spiffe://nonexistent/revoke", headers=auth_headers)
        assert response.status_code == 404

    def test_list_excludes_revoked(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """List should exclude revoked manifests when requested."""
        client.post(
            "/acm",
            json={"agent_spiffe_id": self.AGENT_ID, "manifest": sample_manifest},
            headers=auth_headers,
        )
        client.post(f"/acm/{self.AGENT_ID}/revoke", headers=auth_headers)

        response = client.get("/acm?include_revoked=false", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        # Should not include the revoked manifest
        for item in data["items"]:
            assert item["revoked"] is False


# ── ACM Versions ──────────────────────────────────────────────────


class TestVersions:
    """ACM version history tests."""

    AGENT_ID = "spiffe://acme.org/agent/versioned-bot"

    def test_get_versions(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Get version history for an ACM."""
        client.post(
            "/acm",
            json={"agent_spiffe_id": self.AGENT_ID, "manifest": sample_manifest},
            headers=auth_headers,
        )
        # Update twice
        for _ in range(2):
            updated = dict(sample_manifest)
            updated["metadata"] = {"iteration": _}
            client.put(
                f"/acm/{self.AGENT_ID}",
                json={"manifest": updated},
                headers=auth_headers,
            )
        response = client.get(f"/acm/{self.AGENT_ID}/versions", headers=auth_headers)
        assert response.status_code == 200
        versions = response.json()
        assert len(versions) == 3  # Original + 2 updates


# ── Key Management ────────────────────────────────────────────────


class TestKeyManagement:
    """Signing key management tests."""

    def test_list_keys(self, client: TestClient, auth_headers: dict[str, str]) -> None:
        """List signing keys."""
        response = client.get("/keys", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "keys" in data
        assert len(data["keys"]) >= 1  # At least the auto-generated key

    def test_rotate_key(self, client: TestClient, auth_headers: dict[str, str]) -> None:
        """Rotate the active signing key."""
        response = client.post("/keys/rotate", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert "old_kid" in data
        assert "new_kid" in data
        assert data["old_kid"] != data["new_kid"]

    def test_rotate_creates_new_active(
        self, client: TestClient, auth_headers: dict[str, str]
    ) -> None:
        """After rotation, the new key should be active."""
        client.post("/keys/rotate", headers=auth_headers)
        response = client.get("/keys", headers=auth_headers)
        data = response.json()
        # The active key should be the newest
        assert data["active_kid"] is not None


# ── Audit Log ─────────────────────────────────────────────────────


class TestAuditLog:
    """Audit log tests."""

    AGENT_ID = "spiffe://acme.org/agent/audited-bot"

    def test_create_generates_audit(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Creating an ACM should generate an audit log entry."""
        client.post(
            "/acm",
            json={"agent_spiffe_id": self.AGENT_ID, "manifest": sample_manifest},
            headers=auth_headers,
        )
        response = client.get("/audit", headers=auth_headers)
        assert response.status_code == 200
        entries = response.json()
        # Should have at least one entry for acm.create
        actions = [e["action"] for e in entries]
        assert "acm.create" in actions

    def test_audit_pagination(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Audit log should support pagination."""
        for i in range(5):
            client.post(
                "/acm",
                json={
                    "agent_spiffe_id": f"spiffe://audit/agent/bot-{i}",
                    "manifest": sample_manifest,
                },
                headers=auth_headers,
            )
        response = client.get("/audit?skip=0&limit=3", headers=auth_headers)
        assert response.status_code == 200
        entries = response.json()
        assert len(entries) == 3


# ── Metrics ───────────────────────────────────────────────────────


class TestMetrics:
    """Metrics endpoint tests."""

    def test_metrics_format(self, client: TestClient) -> None:
        """Metrics should be Prometheus-formatted plain text."""
        response = client.get("/metrics")
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/plain; charset=utf-8"
        text = response.text
        assert "# HELP capforge_acm_total" in text
        assert "# HELP capforge_keys_total" in text
        assert "# HELP capforge_uptime_seconds" in text
        assert "capforge_acm_active" in text

    def test_metrics_reflects_state(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Metrics should reflect current server state."""
        # Create 2 ACMs
        for i in range(2):
            client.post(
                "/acm",
                json={
                    "agent_spiffe_id": f"spiffe://metrics/agent/bot-{i}",
                    "manifest": sample_manifest,
                },
                headers=auth_headers,
            )
        response = client.get("/metrics")
        text = response.text
        assert "capforge_acm_total 2" in text


# ── API Contract ──────────────────────────────────────────────────


class TestAPIContract:
    """API contract and error handling tests."""

    def test_404_format(self, client: TestClient, auth_headers: dict[str, str]) -> None:
        """404 errors should return consistent JSON format."""
        response = client.get("/acm/spiffe://missing/agent", headers=auth_headers)
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data

    def test_422_format(self, client: TestClient, auth_headers: dict[str, str]) -> None:
        """422 validation errors should return consistent format."""
        response = client.post(
            "/acm",
            json={"bad_key": "invalid"},
            headers=auth_headers,
        )
        assert response.status_code == 422
        data = response.json()
        assert "detail" in data

    def test_cors_headers(self, client: TestClient) -> None:
        """CORS headers should be present on responses."""
        response = client.options(
            "/health",
            headers={
                "Origin": "https://example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert "access-control-allow-origin" in response.headers


# ── Integration Workflow ──────────────────────────────────────────


class TestIntegration:
    """End-to-end integration workflow."""

    def test_full_workflow(
        self,
        client: TestClient,
        auth_headers: dict[str, str],
        sample_manifest: dict[str, Any],
    ) -> None:
        """Full lifecycle: create → get → sign → verify → revoke → delete."""
        agent_id = "spiffe://acme.org/agent/workflow-bot"

        # Create
        response = client.post(
            "/acm",
            json={"agent_spiffe_id": agent_id, "manifest": sample_manifest},
            headers=auth_headers,
        )
        assert response.status_code == 201
        acm_id = response.json()["id"]

        # Get
        response = client.get(f"/acm/{agent_id}", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["id"] == acm_id

        # Sign
        response = client.post(f"/acm/{agent_id}/sign", headers=auth_headers)
        assert response.status_code == 200
        kid = response.json()["kid"]
        assert kid is not None

        # Verify signed
        response = client.get(f"/acm/{agent_id}", headers=auth_headers)
        assert response.json()["signature"] is not None

        # List keys
        response = client.get("/keys", headers=auth_headers)
        assert response.status_code == 200
        keys = response.json()["keys"]
        kds = [k["kid"] for k in keys]
        assert kid in kds

        # Revoke
        response = client.post(f"/acm/{agent_id}/revoke", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["revoked"] is True

        # Delete
        response = client.delete(f"/acm/{agent_id}", headers=auth_headers)
        assert response.status_code == 200

        # Verify deleted
        response = client.get(f"/acm/{agent_id}", headers=auth_headers)
        assert response.status_code == 404

        # Audit trail should exist
        response = client.get("/audit", headers=auth_headers)
        actions = [e["action"] for e in response.json()]
        assert "acm.create" in actions
        assert "acm.sign" in actions
        assert "acm.revoke" in actions
        assert "acm.delete" in actions
