#!/usr/bin/env python3
"""CapForge Policy Server — example startup script.

Run with::

    python examples/policy_server/server.py

Or with a bearer token::

    CAPFORGE_BEARER_TOKEN=my-secret python examples/policy_server/server.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure the SDK is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from capforge_server import create_app
from capforge_server.config import ServerConfig

# ── Configuration ─────────────────────────────────────────────────

config = ServerConfig()

# Override from environment (already handled by pydantic-settings)
# but we also allow direct overrides here for the example
database_url = os.environ.get("CAPFORGE_DATABASE_URL", "sqlite:///capforge_policy.db")
bearer_token = os.environ.get("CAPFORGE_BEARER_TOKEN", "dev-token-123")
sign_key_path = os.environ.get("CAPFORGE_SIGN_KEY_PATH", "")

# ── Create Application ────────────────────────────────────────────

app = create_app(
    database_url=database_url,
    bearer_token=bearer_token,
    sign_key_path=sign_key_path,
    log_level="info",
)

# ── Main ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("CAPFORGE_HOST", "0.0.0.0")
    port = int(os.environ.get("CAPFORGE_PORT", "8000"))

    print("  CapForge Policy Server starting...")
    print(f"  API:     http://{host}:{port}")
    print(f"  Docs:    http://{host}:{port}/docs")
    print(f"  Health:  http://{host}:{port}/health")
    print(f"  Auth:    {'enabled' if bearer_token else 'disabled'}")
    print(f"  Database: {database_url}")
    print()

    uvicorn.run(app, host=host, port=port, log_level="info")
