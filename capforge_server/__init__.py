"""CapForge Policy Server — Centralized ACM manifest management.

Provides a FastAPI-based REST API for creating, storing, versioning,
signing, revoking, and serving Agent Capability Manifests.

Usage::

    from capforge_server import create_app

    app = create_app(
        database_url="sqlite:///policy.db",
        bearer_token="my-secret-token",
    )
"""

from __future__ import annotations

from capforge_server.app import create_app

__all__ = ["create_app"]
